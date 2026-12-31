"""Validate: run every data quality check and return the results.

Status is one of:
  pass      nothing found
  info      known and documented
  warning   worth a look, but the data is still published
  critical  the run fails and the curated file is not updated
"""
from datetime import date

import pandas as pd

from pipeline import config


def result(check, status, message, details=None):
    return {"check": check, "status": status, "message": message,
            "details": details or []}


def _keys(df, limit=50):
    return [f"{d:%Y-%m-%d} {m}" for d, m in zip(df["date"], df["mode"])][:limit]


def check_types(problems):
    if problems:
        return result("types", "critical", "Source format problem", problems)
    return result("types", "pass", "All columns converted cleanly")


def check_duplicates(df):
    dupes = df[df.duplicated(["date", "mode"])]
    if len(dupes):
        return result("duplicates", "critical",
                      f"{len(dupes)} repeated date-mode pairs", _keys(dupes))
    return result("duplicates", "pass", "One row per date and mode")


def check_modes(df):
    found = set(df["mode"].dropna())
    details = [f"Unknown: {m}" for m in sorted(found - set(config.MODES))]
    details += [f"Not in data: {m}" for m in config.MODES if m not in found]
    if df["mode"].isna().any():
        details.append(f"Blank mode: {int(df['mode'].isna().sum())} rows")
    if details:
        return result("modes", "critical", "Mode list does not match config", details)
    return result("modes", "pass", f"All {len(found)} expected modes present")


def check_negatives(df):
    bad = df[(df["count"] < 0).fillna(False)]
    if len(bad):
        return result("negative_counts", "critical",
                      f"{len(bad)} negative counts", _keys(bad))
    return result("negative_counts", "pass", "No negative counts")


def check_missing_dates(df):
    """Every calendar day from a mode's start to its last row needs a row."""
    details = []
    for mode, rule in config.MODES.items():
        dates = df.loc[df["mode"] == mode, "date"]
        if dates.empty:
            continue  # reported by check_modes
        expected = pd.date_range(rule["start"], dates.max())
        details += [f"{d:%Y-%m-%d} {mode}" for d in expected.difference(dates)]
    if details:
        return result("missing_dates", "critical",
                      f"{len(details)} missing date-mode rows", details[:50])
    return result("missing_dates", "pass", "No gaps in any mode")


def _is_known(row):
    day = row["date"].date()
    return any(row["mode"] == mode and first <= day <= last
               and (not weekend_only or day.weekday() >= 5)
               for mode, first, last, weekend_only in config.KNOWN_NULLS)


def check_nulls(df, today):
    nulls = df[df["count"].isna()]
    if nulls.empty:
        return result("nulls", "pass", "No missing counts")
    known = nulls.apply(_is_known, axis=1).astype(bool)
    recent = nulls["date"] >= pd.Timestamp(today) - pd.Timedelta(
        days=config.PENDING_NULL_DAYS)
    pending = nulls[~known & recent]
    unexplained = nulls[~known & ~recent]
    message = (f"{len(nulls)} missing counts: {int(known.sum())} documented, "
               f"{len(pending)} recent, {len(unexplained)} unexplained")
    status = "warning" if len(pending) + len(unexplained) else "info"
    details = ([f"{k} (recent)" for k in _keys(pending)]
               + [f"{k} (unexplained)" for k in _keys(unexplained)])
    return result("nulls", status, message, details)


def freshness(df, today):
    """Age of each mode, measured from its last date with a real count.

    A row can be published with an empty count. Using the last row's date
    would make a late series look fresher than it is.
    """
    out = []
    for mode, rule in config.MODES.items():
        rows = df[df["mode"] == mode]
        real = rows.loc[rows["count"].notna(), "date"]
        if rows.empty:
            continue  # reported by check_modes
        if real.empty:
            out.append({"mode": mode, "status": "critical", "days_old": None,
                        "last_count": "never",
                        "last_row": f"{rows['date'].max():%Y-%m-%d}"})
            continue
        age = (pd.Timestamp(today) - real.max()).days
        status = ("critical" if age >= rule["fail"]
                  else "warning" if age >= rule["warn"] else "pass")
        out.append({"mode": mode, "status": status, "days_old": age,
                    "last_count": f"{real.max():%Y-%m-%d}",
                    "last_row": f"{rows['date'].max():%Y-%m-%d}"})
    return out


def check_freshness(df, today):
    late = [f for f in freshness(df, today) if f["status"] != "pass"]
    if not late:
        return result("freshness", "pass", "Every mode is up to date")
    status = "critical" if any(f["status"] == "critical" for f in late) else "warning"
    return result("freshness", status, f"{len(late)} modes are late",
                  [f"{f['mode']}: no counts at all" if f["days_old"] is None
                   else f"{f['mode']}: last count {f['last_count']}, "
                        f"{f['days_old']} days old" for f in late])


def check_future_dates(df, today):
    bad = df[df["date"] > pd.Timestamp(today)]
    if len(bad):
        return result("future_dates", "critical",
                      f"{len(bad)} rows are dated in the future", _keys(bad))
    return result("future_dates", "pass", "No future dates")


def validate(df: pd.DataFrame, problems: list[str], today: date) -> list[dict]:
    return [
        check_types(problems),
        check_duplicates(df),
        check_modes(df),
        check_negatives(df),
        check_missing_dates(df),
        check_future_dates(df, today),
        check_nulls(df, today),
        check_freshness(df, today),
    ]


def has_critical(results: list[dict]) -> bool:
    return any(r["status"] == "critical" for r in results)
