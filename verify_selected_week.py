# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 21:02:55 2026

@author: susmitap
"""

import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent

FILE = (
    ROOT / "outputs" / "november_comparison"
    / "iem_raw_november.csv"
)

df = pd.read_csv(FILE)

df["valid"] = pd.to_datetime(df["valid"], utc=True)
df["precip_in"] = pd.to_numeric(
    df["precip_in"], errors="coerce"
)

TZ = "America/Denver"

START = pd.Timestamp("2026-11-18", tz=TZ)
END = pd.Timestamp("2026-11-25", tz=TZ)

THRESHOLD = 0.25

STATIONS = {
    "ABQ": "Albuquerque",
    "SAF": "Santa Fe",
    "ROW": "Roswell",
    "FMN": "Farmington",
    "GUP": "Gallup",
    "TCC": "Tucumcari"
}

hours = pd.date_range(
    START - pd.Timedelta(hours=24),
    END,
    freq="h",
    inclusive="left"
).tz_convert("UTC")

for station, city in STATIONS.items():

    print("\n" + "=" * 60)
    print(city, "-", station)
    print("=" * 60)

    sub = df[df["station"] == station]

    rain = (
        sub.set_index("valid")["precip_in"]
        .reindex(hours)
    )

    rain = rain.where(rain >= 0)

    # Identify missing observations
    missing = rain[rain.isna()]

    print("Missing hours:", len(missing))

    for t in missing.index:
        print("Missing at:", t.tz_convert(TZ))

    # Preserve trace rainfall information
    trace = rain.eq(0.0001)

    numeric_rain = rain.mask(trace, 0)

    rolling = numeric_rain.rolling(
        24, min_periods=24
    ).sum()

    # Conservative trace uncertainty screening
    upper = (
        numeric_rain + trace.astype(float) * 0.01
    ).rolling(24, min_periods=24).sum()

    in_week = (
        (rolling.index >= START)
        & (rolling.index < END)
    )

    selected = rolling.loc[in_week]

    print(
        "Maximum 24-hour rainfall:",
        round(selected.max(), 3),
        "inches"
    )

    print("Trace hours:", int(trace.loc[in_week].sum()))

    # Detect threshold transitions
    above = rolling >= THRESHOLD - 1e-9

    crossings = (
        above
        & (rolling.shift(1) < THRESHOLD - 1e-9)
    )

    events = rolling[crossings & in_week]

    if len(events):

        for t, value in events.items():

            print("\nTHRESHOLD CROSSING")
            print("Hourly record label:", t.tz_convert(TZ))
            print("Accumulation:", round(value, 3))

    elif selected.max() >= THRESHOLD - 1e-9:

        print(
            "Threshold reached, but no confirmed "
            "crossing from below within the week."
        )

    else:

        print("No confirmed threshold crossing.")

    uncertain = (
        (rolling < THRESHOLD - 1e-9)
        & (upper >= THRESHOLD - 1e-9)
        & in_week
    )

    print(
        "Hours with possible trace-related "
        "threshold uncertainty:",
        int(uncertain.sum())
    )

    # Daily measured precipitation
    daily = numeric_rain.copy()
    daily.index = daily.index.tz_convert(TZ)

    daily = daily.resample("D").sum(min_count=24)

    print("\nDAILY PRECIPITATION (inches)")
    print(daily.to_string())

print("\nVerification completed.")