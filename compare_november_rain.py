# -*- coding: utf-8 -*-
"""
Created on Fri Nov 27 22:35:23 2026

@author: susmitap
"""

import pandas as pd
import requests
from pathlib import Path
from io import BytesIO
from datetime import datetime, timezone
import json
import hashlib

# =====================================================
# 1. SETTINGS
# =====================================================

ROOT = Path(__file__).resolve().parent

OUT = ROOT / "outputs" / "november_comparison"
OUT.mkdir(parents=True, exist_ok=True)

STATIONS = {
    "ABQ": "Albuquerque",
    "SAF": "Santa Fe",
    "ROW": "Roswell",
    "FMN": "Farmington",
    "GUP": "Gallup",
    "TCC": "Tucumcari"
}

RAIN_BASED = ["ABQ", "ROW", "FMN", "TCC"]

WEEKS = [
    ("Week 1", "2026-11-07"),
    ("Week 2", "2026-11-14"),
    ("Week 3", "2026-11-21")
]

THRESHOLD = 0.25

# =====================================================
# 2. DOWNLOAD REAL HOURLY PRECIPITATION
# =====================================================

url = (
    "https://mesonet.agron.iastate.edu/"
    "cgi-bin/request/hourlyprecip.py"
)

params = {
    "network": "NM_ASOS",
    "station": ",".join(STATIONS),
    "sts": "2026-11-06T07:00:00Z",
    "ets": "2026-11-28T07:00:00Z",
    "tz": "UTC",
    "lalo": 1
}

print("Downloading real rainfall observations...")

response = requests.get(
    url, params=params, timeout=120
)
response.raise_for_status()

df = pd.read_csv(BytesIO(response.content))

required = {"station", "valid", "precip_in"}

if not required.issubset(df.columns):
    raise ValueError("Unexpected IEM response format.")

# Save original data without modification
(OUT / "iem_raw_november.csv").write_bytes(
    response.content
)

metadata = {
    "source": response.url,
    "retrieved_utc": datetime.now(timezone.utc).isoformat(),
    "sha256": hashlib.sha256(response.content).hexdigest()
}

(OUT / "source_metadata.json").write_text(
    json.dumps(metadata, indent=2),
    encoding="utf-8"
)

df["valid"] = pd.to_datetime(
    df["valid"], utc=True
)

df["precip_in"] = pd.to_numeric(
    df["precip_in"], errors="coerce"
)

print("Downloaded records:", len(df))

# =====================================================
# 3. COMPARE THE THREE WEEKS
# =====================================================

results = []

for week, date in WEEKS:

    start = pd.Timestamp(
        date, tz="America/Denver"
    ).tz_convert("UTC")

    end = start + pd.Timedelta(days=7)

    # Include previous 24 hours for rolling calculation
    hours = pd.date_range(
        start - pd.Timedelta(hours=24),
        end,
        freq="h",
        inclusive="left"
    )

    for station, city in STATIONS.items():

        sub = df[df["station"] == station].copy()

        if sub["valid"].duplicated().any():
            raise ValueError(
                f"Duplicate observations for {station}"
            )

        rain = (
            sub.set_index("valid")["precip_in"]
            .reindex(hours)
        )

        # Invalid or missing rainfall remains missing
        rain = rain.where(rain >= 0)

        # IEM trace marker: 0.0001 inches
        trace = rain.eq(0.0001)

        rain = rain.mask(trace, 0)

        rolling = rain.rolling(
            24, min_periods=24
        ).sum()

        in_week = (hours >= start) & (hours < end)

        weekly_rain = rain.loc[in_week]
        weekly_rolling = rolling.loc[in_week]

        missing = int(weekly_rain.isna().sum())
        missing_lookback = int(rain.isna().sum())

        maximum = weekly_rolling.max()

        # Screen trace uncertainty using the
        # conservative convention in Version 5
        trace_upper = (
            rain + trace.astype(float) * 0.01
        ).rolling(24, min_periods=24).sum()

        trace_uncertain = bool(
            (
                (weekly_rolling < THRESHOLD)
                & (trace_upper.loc[in_week] >= THRESHOLD)
            ).any()
        )

        if pd.notna(maximum) and maximum >= THRESHOLD - 1e-9:
            status = "Threshold reached"
        elif missing_lookback > 0 or trace_uncertain:
            status = "Uncertain"
        else:
            status = "Below threshold"

        results.append({
            "Week": week,
            "Start_date": date,
            "City": city,
            "Station": station,
            "Rain_based_schedule": station in RAIN_BASED,
            "Weekly_rain_in": (
                round(weekly_rain.sum(), 3)
                if missing == 0 else None
            ),
            "Max_24hr_in": round(maximum, 3),
            "Missing_hours": missing,
            "Missing_with_lookback": missing_lookback,
            "Trace_hours": int(trace.loc[in_week].sum()),
            "Trace_uncertain": trace_uncertain,
            "Status": status
        })

# =====================================================
# 4. SAVE AND DISPLAY RESULTS
# =====================================================

results = pd.DataFrame(results)

results.to_csv(
    OUT / "weekly_comparison.csv",
    index=False
)

print("\nWEEKLY RAINFALL COMPARISON\n")
print(results.to_string(index=False))

print("\nSUMMARY\n")

for week, group in results.groupby("Week"):

    triggered = (
        group["Status"].eq("Threshold reached")
        & group["Rain_based_schedule"]
    ).sum()

    print(
        week,
        "| Rain-based sites reaching threshold:",
        triggered,
        "| Missing hours including lookback:",
        group["Missing_with_lookback"].sum()
    )

print("\nResults saved in:")
print(OUT)