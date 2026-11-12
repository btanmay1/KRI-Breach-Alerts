"""Demo KRI values for Nov 2025 - Oct 2026 with scripted scenarios, so every alert rule fires at least once."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

MONTHS = [str(p) for p in pd.period_range("2025-11", "2026-10", freq="M")]

SCRIPTED = {
    # stable / green with noise
    "K01": [2.1, 2.3, 2.2, 2.4, 2.5, 2.3, 2.6, 2.7, 2.6, 2.8, 2.75, 2.85],   # creeping up -> APPROACHING_LIMIT
    "K02": [1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 0, 1],                               # stays green
    "K03": [0.2, 0.3, 0.2, 0.3, 0.2, 1.4, 0.3, 0.2, 0.3, 0.2, 0.3, 0.2],       # one-off RED_BREACH then RECOVERED
    "K04": [3.5, 3.8, 4.1, 4.6, 5.4, 6.2, 7.1, 8.4, 9.6, 10.8, 12.5, 13.1],   # deteriorating -> amber -> red -> RED_PERSISTENT
    "K05": [1.8, 2.0, 1.7, 1.9, 2.1, 1.8, 2.0, 1.7, 1.9, 1.8, 2.1, 1.9],       # stays green
    "K06": [91, 90, 92, 89, 88, 84, 82, 80, 83, 86, 88, 89],                  # higher-is-better: amber for 4 months then recovers
    "K07": [1.2, 1.3, 1.1, 1.0, 1.3, 1.2, 1.1, 1.2, 1.3, 1.2, 1.1, 1.2],      # stays green
    "K08": [99.0, 98.8, 99.1, 98.9, 99.2, 99.0, 98.7, 98.9, 98.1, 97.6, 97.0, 96.2],  # green but worsening -> DETERIORATING_TREND
    "K09": [1, 1, 1, 0, 0, 1, 1, 1, None, 1, 3, 1],                            # missing submission in Jul 2026 -> DATA_MISSING; NEW_AMBER Sep
    "K10": [34, 33, 35, 34, 33, 35, 34, 33, 35, 34, 33, 34],                  # stays green
}


def build(path: Path) -> pd.DataFrame:
    rows = [(k, m, v) for k, vals in SCRIPTED.items() for m, v in zip(MONTHS, vals)]
    df = pd.DataFrame(rows, columns=["kri_id", "month", "value"])
    df = df[df.value.notna()]  # a missing submission is simply absent from the feed
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return df


if __name__ == "__main__":
    build(Path(__file__).resolve().parent.parent / "data" / "kri_values.csv")
    print(np.array(MONTHS))
