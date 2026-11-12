"""Route alerts through the escalation matrix and build HTML e-mails (dry run writes .eml files; --send uses SMTP)."""
from __future__ import annotations

import html
import os
import smtplib
from datetime import date, timedelta
from email.message import EmailMessage
from pathlib import Path

import pandas as pd

from .rules import SEVERITY_RANK, Alert, status

COLOURS = {"Green": "#C6EFCE", "Amber": "#FFEB9C", "Red": "#FFC7CE", "Missing": "#E7E6E6"}


def recipients(severity: str, kri: pd.Series, policy: dict) -> list[str]:
    roles = policy["escalation_matrix"][severity]
    return [kri.owner_email if r == "owner" else policy["recipients"][r] for r in roles]


def build_email(kri: pd.Series, alerts: list[Alert], history: pd.DataFrame, month: str, policy: dict) -> EmailMessage:
    top = max(alerts, key=lambda a: SEVERITY_RANK[a.severity])
    due = date.fromisoformat(month + "-01") + pd.offsets.MonthEnd(1) + timedelta(days=policy["response_due_days"][top.severity])
    h = history[history.month <= month].sort_values("month").tail(6)
    rows = "".join(
        f"<tr><td style='padding:4px 10px'>{m}</td><td style='padding:4px 10px;text-align:right'>{'' if pd.isna(v) else f'{v:g}'}</td>"
        f"<td style='padding:4px 10px;background:{COLOURS[s]}'>{s}</td></tr>"
        for m, v, s in ((r.month, r.value, status(r.value, kri)) for r in h.itertuples()))
    items = "".join(f"<li><b>{a.rule}</b> ({a.severity}): {html.escape(a.message)}</li>" for a in sorted(alerts, key=lambda a: -SEVERITY_RANK[a.severity]))
    body = f"""<html><body style="font-family:Segoe UI,Arial,sans-serif;font-size:14px;color:#0b0b0b">
<p>KRI <b>{kri.kri_id} - {html.escape(kri['name'])}</b> has triggered the following alert(s) for <b>{month}</b>:</p>
<ul>{items}</ul>
<p><b>Owner:</b> {html.escape(kri.owner)}<br><b>Severity:</b> {top.severity}<br>
<b>Response required by:</b> {due:%d %b %Y} (root cause, action plan and target date)</p>
<table style="border-collapse:collapse;border:1px solid #ccc"><tr style="background:#1F3864;color:#fff">
<th style="padding:4px 10px">Month</th><th style="padding:4px 10px">Value ({kri.unit})</th><th style="padding:4px 10px">Status</th></tr>{rows}</table>
<p style="color:#52514e;font-size:12px">Limits: green {'&le;' if kri.direction == 'lower_is_better' else '&ge;'} {kri.green_limit:g},
red beyond {kri.amber_limit:g}. Automated message from the KRI monitoring process.</p></body></html>"""
    msg = EmailMessage()
    msg["From"] = policy["smtp"]["from"]
    msg["To"] = ", ".join(dict.fromkeys(recipients(top.severity, kri, policy)))
    msg["Subject"] = f"[KRI {top.severity.upper()}] {kri.kri_id} {kri['name']} - {month}"
    msg.set_content(f"KRI {kri.kri_id} alerts for {month}:\n" + "\n".join(f"- {a.rule} ({a.severity}): {a.message}" for a in alerts))
    msg.add_alternative(body, subtype="html")
    return msg


def deliver(msg: EmailMessage, outbox: Path, send: bool, policy: dict) -> str:
    outbox.mkdir(parents=True, exist_ok=True)
    name = msg["Subject"].split("] ")[1].split(" ")[0] + "_" + msg["Subject"].rsplit(" - ", 1)[1] + ".eml"
    (outbox / name).write_bytes(bytes(msg))
    if not send:
        return f"dry-run: {outbox / name}"
    s = policy["smtp"]
    with smtplib.SMTP(os.environ[s["host_env"]], int(os.environ.get(s["port_env"], 587))) as smtp:
        smtp.starttls()
        smtp.login(os.environ[s["user_env"]], os.environ[s["password_env"]])
        smtp.send_message(msg)
    return "sent"
