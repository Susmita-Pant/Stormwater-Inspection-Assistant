# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 20:59:16 2026

@author: susmitap
"""

import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs" / "november_comparison"

# Read previously downloaded REAL rainfall
df = pd.read_csv(OUT / "iem_raw_november.csv")

df["valid"] = pd.to_datetime(df["valid"], utc=True)
df["precip_in"] = pd.to_numeric(
    df["precip_in"], errors="coerce"
)

stations = ["ABQ", "SAF", "ROW", "FMN", "GUP", "TCC"]
rain_based = ["ABQ", "ROW", "FMN", "TCC"]

results = []

for date in pd.date_range("2026-11-07", "2026-11-21"):

    start = date.tz_localize("America/Denver").tz_convert("UTC")
    end = start + pd.Timedelta(days=7)

    hours = pd.date_range(
        start - pd.Timedelta(hours=24),
        end,
        freq="h",
        inclusive="left"
    )

    row = {
        "Start": date.strftime("%Y-%m-%d"),
        "End": (date + pd.Timedelta(days=6)).strftime("%Y-%m-%d")
    }

    missing = 0
    triggered = 0

    for station in stations:

        sub = df[df["station"] == station]

        rain = (
            sub.set_index("valid")["precip_in"]
            .reindex(hours)
        )

        rain = rain.where(rain >= 0)

        missing += rain.isna().sum()

        # Treat trace rainfall as zero for screening
        rain = rain.mask(rain.eq(0.0001), 0)

        rolling = rain.rolling(24, min_periods=24).sum()

        maximum = rolling.loc[rolling.index >= start].max()

        row[station] = round(maximum, 3)

        if station in rain_based and maximum >= 0.25 - 1e-9:
            triggered += 1

    row["Triggered_sites"] = triggered
    row["Missing_hours"] = missing

    results.append(row)

results = pd.DataFrame(results)

print("\nALL SEVEN-DAY PERIODS\n")
print(results.to_string(index=False))

print("\nPREFERRED CANDIDATES\n")

preferred = results[
    results["Triggered_sites"].between(1, 2)
].sort_values(
    ["Missing_hours", "Start"],
    ascending=[True, False]
)

print(preferred.to_string(index=False))

results.to_csv(
    OUT / "rolling_week_comparison.csv",
    index=False
)