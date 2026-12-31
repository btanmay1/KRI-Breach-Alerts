# KRI Breach Alerts

**Watches key risk indicators every month and e-mails the right person once, not every time.**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square) ![Pandas](https://img.shields.io/badge/Pandas-150458?style=flat-square) ![HTML email](https://img.shields.io/badge/HTML_email-E34F26?style=flat-square)

## What it sees

| Indicator | N | D | J | F | M | A | M | J | J | A | S | O |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| K03 High-risk customers without sign-off | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 | 🔴 | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 |
| K04 Applications breaching 48-hour SLA | 🟢 | 🟢 | 🟢 | 🟢 | 🟡 | 🟡 | 🟡 | 🟡 | 🟡 | 🔴 | 🔴 | 🔴 |
| K06 Disputes resolved within 30 days | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 | 🟡 | 🟡 | 🟡 | 🟡 | 🟢 | 🟢 | 🟢 |
| K09 Overdue audit issues | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | 🟢 | 🟡 | 🟢 |

🟢 fine · 🟡 warning · 🔴 breach · ⚪ value missing. November 2025 to October 2026, four of ten indicators shown.

## What it does about it

```mermaid
flowchart LR
    V[Monthly values] --> R[8 alert rules]
    R --> S{Already told<br/>someone?}
    S -->|no, or it got worse| E[Send e-mail]
    S -->|yes, unchanged| L[Log only]
    E --> O[Owner]
    E -->|high| M[+ Risk manager]
    E -->|critical| H[+ Head of risk]
    E -->|red for 2+ months| C[+ CRO]
    style C fill:#dc2626,color:#fff
```

Over the year, 39 monthly alerts became only **20 e-mails**. The other 19 were repeats, so nobody was told twice.

It also warns early, when an indicator is still green but has worsened three months in a row.

## Run it

```bash
pip install -r requirements.txt
python -m kri_alerts.run --replay           # replay the whole year
python -m kri_alerts.run --month 2026-10    # one normal monthly run
python -m pytest -q
```

Nothing is really sent unless you add `--send`. E-mails are saved as files you can open: [see examples](sample_output/outbox). All values and addresses are made up.


📄 Rules, assumptions and full documentation: [docs/DETAILS.md](docs/DETAILS.md)
