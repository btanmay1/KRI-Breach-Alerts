"""Monthly KRI alert run.

    python -m kri_alerts.run --month 2026-10          # one month (dry run: e-mails written to outbox/)
    python -m kri_alerts.run --replay                 # replay every month in order, carrying alert state forward
    python -m kri_alerts.run --month 2026-10 --send   # send via SMTP (credentials from environment variables)

Alert state (state/alert_state.json) prevents repeat e-mails: an alert is e-mailed when it first opens or when its
severity goes up; while it stays open it is logged but not re-sent; it closes when the rule no longer fires.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pandas as pd

from . import notify as N
from .demo import build as build_demo
from .rules import SEVERITY_RANK, evaluate, status

ROOT = Path(__file__).resolve().parent.parent


def load(root: Path = ROOT) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    kris = pd.read_csv(root / "config" / "kri_definitions.csv")
    values_path = root / "data" / "kri_values.csv"
    if not values_path.exists():
        build_demo(values_path)
    values = pd.read_csv(values_path, dtype={"month": str})
    policy = json.loads((root / "config" / "alert_policy.json").read_text())
    return kris, values, policy


def run_month(month: str, kris: pd.DataFrame, values: pd.DataFrame, policy: dict, state: dict, outbox: Path,
              send: bool = False) -> tuple[list[dict], dict]:
    log, new_state = [], {}
    for _, kri in kris.iterrows():
        hist = values[values.kri_id == kri.kri_id]
        alerts = evaluate(kri, hist, month, policy)
        to_send = []
        for a in alerts:
            key = f"{a.kri_id}|{a.rule}"
            prev = state.get(key)
            is_new = prev is None
            escalated = prev is not None and SEVERITY_RANK[a.severity] > SEVERITY_RANK[prev["severity"]]
            notify = is_new or escalated
            new_state[key] = {"opened": prev["opened"] if prev else month, "severity": a.severity, "last_seen": month}
            if notify:
                to_send.append(a)
            log.append({"month": month, "kri_id": a.kri_id, "kri": kri["name"], "rule": a.rule, "severity": a.severity,
                        "message": a.message, "open_since": new_state[key]["opened"],
                        "notified": "yes" if notify else "no (already open)",
                        "recipients": ", ".join(dict.fromkeys(N.recipients(a.severity, kri, policy))) if notify else ""})
        if to_send:
            msg = N.build_email(kri, to_send, hist, month, policy)
            N.deliver(msg, outbox / month, send, policy)
    closed = [k for k in state if k not in new_state]
    for k in closed:
        kid, rule = k.split("|")
        log.append({"month": month, "kri_id": kid, "kri": kris.set_index("kri_id").at[kid, "name"], "rule": rule, "severity": "-",
                    "message": "Condition no longer present; alert closed.", "open_since": state[k]["opened"],
                    "notified": "closed", "recipients": ""})
    return log, new_state


def status_matrix(kris: pd.DataFrame, values: pd.DataFrame, months: list[str]) -> pd.DataFrame:
    rows = []
    for _, k in kris.iterrows():
        v = values[values.kri_id == k.kri_id].set_index("month").value
        rows.append({"kri_id": k.kri_id, **{m: status(v.get(m, float("nan")), k) for m in months}})
    return pd.DataFrame(rows)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--month")
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--send", action="store_true", help="send via SMTP instead of dry run")
    ap.add_argument("--out", type=Path, default=ROOT / "output")
    a = ap.parse_args(argv)

    kris, values, policy = load()
    months = sorted(values.month.unique())
    state_file = a.out / "state" / "alert_state.json"
    if a.replay:
        if a.out.exists():
            shutil.rmtree(a.out)
        run_months, state = months, {}
    else:
        run_months = [a.month or months[-1]]
        state = json.loads(state_file.read_text()) if state_file.exists() else {}

    full_log = []
    for m in run_months:
        log, state = run_month(m, kris, values, policy, state, a.out / "outbox", a.send)
        full_log += log
        sent = sum(r["notified"] == "yes" for r in log)
        print(f"{m}: {sum(r['severity'] != '-' for r in log):2d} alerts open | {sent:2d} notified | "
              + ", ".join(f"{r['kri_id']} {r['rule']}" for r in log if r["notified"] == "yes"))

    a.out.mkdir(parents=True, exist_ok=True)
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, indent=2))
    log_df = pd.DataFrame(full_log)
    log_path = a.out / "alert_log.csv"
    log_df.to_csv(log_path, mode="a" if (log_path.exists() and not a.replay) else "w", header=not (log_path.exists() and not a.replay), index=False)
    status_matrix(kris, values, months).to_csv(a.out / "kri_status_matrix.csv", index=False)
    print(f"\nLog: {log_path} | e-mails: {a.out / 'outbox'} ({'sent' if a.send else 'dry run'})")


if __name__ == "__main__":
    main()
