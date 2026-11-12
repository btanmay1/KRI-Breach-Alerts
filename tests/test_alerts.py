import json
from pathlib import Path

import pandas as pd
import pytest

from kri_alerts.notify import build_email, recipients
from kri_alerts.rules import evaluate, status
from kri_alerts.run import run_month

ROOT = Path(__file__).resolve().parent.parent
POLICY = json.loads((ROOT / "config" / "alert_policy.json").read_text())
LOW = pd.Series({"kri_id": "KX", "name": "Test KRI", "unit": "%", "direction": "lower_is_better", "green_limit": 5.0,
                 "amber_limit": 10.0, "owner": "Owner", "owner_email": "owner@example.com"})
HIGH = LOW.copy()
HIGH.update({"direction": "higher_is_better", "green_limit": 95.0, "amber_limit": 90.0})


def hist(vals, kid="KX"):
    months = [str(p) for p in pd.period_range("2026-01", periods=len(vals), freq="M")]
    return pd.DataFrame({"kri_id": kid, "month": months, "value": vals}), months[-1]


def rules_fired(kri, vals):
    h, m = hist(vals)
    return {a.rule for a in evaluate(kri, h.dropna(), m, POLICY)}


@pytest.mark.parametrize("kri,v,expected", [(LOW, 5.0, "Green"), (LOW, 5.01, "Amber"), (LOW, 10.0, "Amber"), (LOW, 10.01, "Red"),
                                            (HIGH, 95.0, "Green"), (HIGH, 94.9, "Amber"), (HIGH, 89.9, "Red")])
def test_status_boundaries(kri, v, expected):
    assert status(v, kri) == expected


def test_red_then_escalated():
    assert rules_fired(LOW, [3, 3, 12]) >= {"RED_BREACH"}
    assert "RED_PERSISTENT" in rules_fired(LOW, [3, 12, 12])


def test_amber_new_and_persistent():
    assert "NEW_AMBER" in rules_fired(LOW, [3, 3, 6])
    assert "AMBER_PERSISTENT" in rules_fired(LOW, [6, 7, 6])


def test_trend_and_approaching_and_recovered():
    assert "DETERIORATING_TREND" in rules_fired(LOW, [1, 2, 3, 4])
    assert "APPROACHING_LIMIT" in rules_fired(LOW, [1, 1, 4.5])       # band 5, 25% = 1.25 -> >= 3.75
    assert "APPROACHING_LIMIT" not in rules_fired(LOW, [1, 1, 3.0])
    assert "RECOVERED" in rules_fired(LOW, [3, 7, 3])
    assert "DETERIORATING_TREND" in rules_fired(HIGH, [99, 98, 97, 96])


def test_missing_submission():
    h, m = hist([3, 3, None])
    assert {a.rule for a in evaluate(LOW, h.dropna(), m, POLICY)} == {"DATA_MISSING"}


def test_escalation_matrix():
    assert recipients("Low", LOW, POLICY) == ["owner@example.com"]
    assert "chief.risk.officer@example.com" in recipients("Escalated", LOW, POLICY)
    assert "chief.risk.officer@example.com" not in recipients("Critical", LOW, POLICY)


def test_dedup_state_suppresses_repeats_and_closes(tmp_path):
    kris = pd.DataFrame([LOW])
    h, _ = hist([6, 6, 6, 6, 3])            # amber x4 then green
    months = sorted(h.month)
    state, logs = {}, []
    for m in months:
        log, state = run_month(m, kris, h, POLICY, state, tmp_path)
        logs.append({r["rule"]: r["notified"] for r in log})
    assert logs[2]["AMBER_PERSISTENT"] == "yes"                 # opens in month 3
    assert logs[3]["AMBER_PERSISTENT"] == "no (already open)"   # not re-sent in month 4
    assert logs[4]["AMBER_PERSISTENT"] == "closed"              # closes on recovery
    assert logs[4]["RECOVERED"] == "yes"


def test_email_contents():
    h, m = hist([3, 12, 12])
    alerts = evaluate(LOW, h, m, POLICY)
    msg = build_email(LOW, alerts, h, m, POLICY)
    assert msg["Subject"].startswith("[KRI ESCALATED] KX")
    assert "chief.risk.officer@example.com" in msg["To"]
