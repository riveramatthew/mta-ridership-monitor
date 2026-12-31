"""Every setting and data quality threshold lives here."""
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "raw"
CURATED_FILE = ROOT / "curated" / "daily_ridership.parquet"
REPORT_FILE = ROOT / "reports" / "quality_report.json"
REVISIONS_FILE = ROOT / "reports" / "revisions.csv"

DATASET_ID = "sayj-mze2"
API_URL = f"https://data.ny.gov/resource/{DATASET_ID}.json"
PAGE_SIZE = 5000
TIMEOUT_SECONDS = 60
LOOKBACK_DAYS = 14
TIMEZONE = "America/New_York"

FIRST_DATE = date(2020, 3, 1)
CONGESTION_START = date(2025, 1, 5)

# These limits are judgment calls based on the lag seen in December 2026.
# start     = first date the series should have a row
# warn/fail = days since the last date with a real (non-null) count
MODES = {
    "Subway":      {"start": FIRST_DATE, "warn": 4, "fail": 10},
    "Bus":         {"start": FIRST_DATE, "warn": 4, "fail": 10},
    "LIRR":        {"start": FIRST_DATE, "warn": 4, "fail": 10},
    "MNR":         {"start": FIRST_DATE, "warn": 4, "fail": 10},
    "SIR":         {"start": FIRST_DATE, "warn": 4, "fail": 10},
    "AAR":         {"start": FIRST_DATE, "warn": 4, "fail": 10},
    "BT":          {"start": FIRST_DATE, "warn": 4, "fail": 10},
    # The congestion series normally publish later than the others.
    "CBD Entries": {"start": CONGESTION_START, "warn": 7, "fail": 21},
    "CRZ Entries": {"start": CONGESTION_START, "warn": 7, "fail": 21},
}

# Nulls that were reviewed and documented in docs/overview.md.
# (mode, first date, last date, weekends only)
KNOWN_NULLS = [("SIR", date(2020, 6, 21), date(2021, 8, 15), True)]

# A null this recent is probably a late count, not a permanent gap.
PENDING_NULL_DAYS = 30
