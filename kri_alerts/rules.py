"""KRI status and alert rules.

Status: Green / Amber / Red against two limits, honouring direction (lower- or higher-is-better).
Alert rules, evaluated for one reporting month using the KRI's history up to that month:

  DATA_MISSING        no value submitted for the month                                 High
  RED_BREACH          status is Red                                                    Critical
  RED_PERSISTENT      Red for >= escalate_red_after_months consecutive months          Escalated
  NEW_AMBER           moved from Green to Amber                                        Medium
  AMBER_PERSISTENT    Amber or worse for >= persistent_months consecutive months       High
  DETERIORATING_TREND worsened in each of the last trend_months months (any status)    Medium
  APPROACHING_LIMIT   Green but within approaching_band_fraction of the green-to-red band           Low
  RECOVERED           back to Green after being Amber/Red last month                   Info
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

SEVERITY_RANK = {"Info": 0, "Low": 1, "Medium": 2, "High": 3, "Critical": 4, "Escalated": 5}


def status(value: float, kri: pd.Series) -> str:
    if pd.isna(value):
        return "Missing"
    lower = kri.direction == "lower_is_better"
    if (value <= kri.green_limit) if lower else (value >= kri.green_limit):
        return "Green"
    if (value <= kri.amber_limit) if lower else (value >= kri.amber_limit):
        return "Amber"
    return "Red"


def worse(a: float, b: float, kri: pd.Series) -> bool:
    """True if value b is worse than value a."""
    return b > a if kri.direction == "lower_is_better" else b < a


@dataclass
class Alert:
    kri_id: str
    month: str
    rule: str
    severity: str
    message: str


def evaluate(kri: pd.Series, history: pd.DataFrame, month: str, policy: dict) -> list[Alert]:
    """history: rows for this KRI with columns month, value (any months; only those <= month are used)."""
    h = history[history.month <= month].sort_values("month")
    months = sorted(set(h.month))
    vals = h.set_index("month").value
    out: list[Alert] = []
    A = lambda rule, sev, msg: out.append(Alert(kri.kri_id, month, rule, sev, msg))
    fmt = lambda v: f"{v:g}{'%' if kri.unit == '%' else ''}"
    limits = f"green {'<=' if kri.direction == 'lower_is_better' else '>='} {fmt(kri.green_limit)}, red beyond {fmt(kri.amber_limit)}"

    if month not in vals.index or pd.isna(vals.get(month)):
        A("DATA_MISSING", "High", f"No value submitted for {month}. The KRI cannot be assessed.")
        return out

    st = [status(vals[m], kri) for m in months]
    cur, v = st[-1], vals[month]
    prev = st[-2] if len(st) > 1 else None

    def run_length(pred) -> int:
        n = 0
        for s in reversed(st):
            if not pred(s):
                break
            n += 1
        return n

    red_run = run_length(lambda s: s == "Red")
    bad_run = run_length(lambda s: s in ("Amber", "Red"))

    if cur == "Red":
        if red_run >= policy["escalate_red_after_months"]:
            A("RED_PERSISTENT", "Escalated", f"Red for {red_run} consecutive months (now {fmt(v)}; {limits}). Escalated to CRO.")
        else:
            A("RED_BREACH", "Critical", f"Breached the red limit at {fmt(v)} ({limits}).")
    elif cur == "Amber":
        if bad_run >= policy["persistent_months"]:
            A("AMBER_PERSISTENT", "High", f"Amber or worse for {bad_run} consecutive months (now {fmt(v)}; {limits}).")
        elif prev == "Green":
            A("NEW_AMBER", "Medium", f"Moved from Green to Amber at {fmt(v)} ({limits}).")
    else:  # Green
        if prev in ("Amber", "Red"):
            A("RECOVERED", "Info", f"Back to Green at {fmt(v)} after {prev} last month.")
        margin = policy["approaching_band_fraction"] * abs(kri.amber_limit - kri.green_limit)
        near = (kri.green_limit - v <= margin) if kri.direction == "lower_is_better" else (v - kri.green_limit <= margin)
        if near:
            A("APPROACHING_LIMIT", "Low", f"Green but close to the green limit ({fmt(v)} vs {fmt(kri.green_limit)}; "
                                          f"early-warning zone = {policy['approaching_band_fraction']:.0%} of the green-to-red band).")

    n = policy["trend_months"]
    recent = [vals[m] for m in months[-(n + 1):]]
    if len(recent) == n + 1 and all(worse(recent[i], recent[i + 1], kri) for i in range(n)) and cur != "Red":
        A("DETERIORATING_TREND", "Medium", f"Worsened {n} months in a row: " + " -> ".join(fmt(x) for x in recent) + ".")
    return out
