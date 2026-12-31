# KRI Breach Alerts

A monthly key risk indicator (KRI) monitoring job. It checks each KRI against its green/amber/red limits and its
recent trend, routes alerts through an escalation matrix, and sends one HTML e-mail per KRI that tells the owner
what happened and when a response is due. It keeps alert state between runs, so people are told once when something
goes wrong, again only if it gets worse, and once more when it recovers.

## 1. Alert rules

| Rule | Fires when | Severity | Who is told |
|---|---|---|---|
| `DATA_MISSING` | No value was submitted for the month | High | Owner, Risk Manager |
| `RED_BREACH` | Value is beyond the red limit | Critical | Owner, Risk Manager, Head of ORM |
| `RED_PERSISTENT` | Red for 2+ consecutive months | Escalated | … + CRO |
| `NEW_AMBER` | Moved from Green to Amber | Medium | Owner |
| `AMBER_PERSISTENT` | Amber or worse for 3+ consecutive months | High | Owner, Risk Manager |
| `DETERIORATING_TREND` | Worse in each of the last 3 months, even while Green | Medium | Owner |
| `APPROACHING_LIMIT` | Green, but in the early-warning zone (the 25% of the green-to-red band nearest the green limit) | Low | Owner |
| `RECOVERED` | Back to Green after Amber or Red | Info | Owner |

Limits support **lower-is-better** KRIs (e.g. SLA breaches) and **higher-is-better** KRIs (e.g. control test pass rate).
KRI definitions are in [`config/kri_definitions.csv`](../config/kri_definitions.csv). Thresholds, recipients, the escalation
matrix and response deadlines (Critical 2 days … Low 30 days) are in [`config/alert_policy.json`](../config/alert_policy.json).

## 2. Alert state (no alert fatigue)

`state/alert_state.json` records which alerts are open:

- **New** alert, or an open alert whose **severity rises** → e-mailed
- Alert **still open** → logged as "already open", not e-mailed again
- Rule **no longer fires** → logged as "closed"

## 3. Demo: 12 monthly runs replayed

10 KRIs from Nov 2025 to Oct 2026, with scripted scenarios: an onboarding SLA KRI that deteriorates through amber
into persistent red, a one-off red breach that recovers, a higher-is-better disputes KRI that sits in amber for four
months, a control-test pass rate that slides while still green, a missing submission, and stable KRIs.

```
2025-12:  1 notified | K04 APPROACHING_LIMIT
2026-02:  1 notified | K04 DETERIORATING_TREND
2026-03:  2 notified | K01 APPROACHING_LIMIT, K04 NEW_AMBER
2026-04:  3 notified | K03 RED_BREACH, K06 NEW_AMBER, K06 DETERIORATING_TREND
2026-05:  3 notified | K01 APPROACHING_LIMIT, K03 RECOVERED, K04 AMBER_PERSISTENT
2026-06:  1 notified | K06 AMBER_PERSISTENT
2026-07:  1 notified | K09 DATA_MISSING
2026-08:  3 notified | K04 RED_BREACH, K06 RECOVERED, K06 APPROACHING_LIMIT
2026-09:  3 notified | K04 RED_PERSISTENT (escalated to CRO), K08 DETERIORATING_TREND, K09 NEW_AMBER
2026-10:  2 notified | K08 APPROACHING_LIMIT, K09 RECOVERED
```

Across the year there were 39 alert-months, but only **20 notifications** were sent. The other 19 were repeats of alerts
that were already open, and they were suppressed. All 8 rule types fired at least once. A sample escalation e-mail is in
[`sample_output/outbox/2026-09/K04_2026-09.eml`](../sample_output/outbox/2026-09):

> **[KRI ESCALATED] K04 Applications breaching 48-hour onboarding SLA - 2026-09**
> To: owner, risk manager, head of ORM, CRO · RED_PERSISTENT: Red for 2 consecutive months (now 12.5%; green <= 5%,
> red beyond 10%) · Response required by 02 Oct 2026 · with a 6-month value and status table

## 4. How to run

```bash
pip install -r requirements.txt
python -m kri_alerts.run --replay           # replay all 12 months from a clean state
python -m kri_alerts.run --month 2026-10    # a normal monthly run (uses and updates saved state)
python -m kri_alerts.run --month 2026-10 --send   # actually send; needs KRI_SMTP_HOST/PORT/USER/PASSWORD env vars
python -m pytest -q
```

The default is a **dry run**: e-mails are written as `.eml` files to `output/outbox/<month>/`, and you can open them in
Outlook. Nothing is sent unless you pass `--send`.

## 5. Outputs

| File | Contents |
|---|---|
| `output/alert_log.csv` | Every alert each month: rule, severity, message, open since, notified / already open / closed, recipients |
| `output/kri_status_matrix.csv` | KRI × month Green/Amber/Red/Missing |
| `output/outbox/<month>/*.eml` | One HTML e-mail per KRI with new or escalated alerts |
| `output/state/alert_state.json` | Open alerts carried to the next run |

## 6. Assumptions

- KRI values, owners and e-mail addresses are **illustrative** (all `@example.com`).
- A missing month is treated as an alert in its own right. It is not filled in.
