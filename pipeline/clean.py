"""Clean: convert types and merge new rows into the curated table.

Cleaning never hides a problem. Duplicates are kept and bad values are
reported, so that validate.py can decide what to do about them.
"""
import pandas as pd

COLUMNS = ["date", "mode", "count"]


def clean(rows: list[dict]) -> tuple[pd.DataFrame, list[str]]:
    """Return a typed DataFrame and a list of conversion problems."""
    if not rows:
        return _empty(), ["The API returned no rows"]

    raw = pd.DataFrame(rows)
    # Socrata leaves out null fields, so a column is only truly missing
    # when no row has it.
    missing = [c for c in COLUMNS if c not in raw.columns]
    if missing:
        return _empty(), [f"Missing columns: {missing}"]

    problems = []
    extra = sorted(set(raw.columns) - set(COLUMNS))
    if extra:
        problems.append(f"Unexpected columns: {extra}")

    dates = pd.to_datetime(raw["date"], errors="coerce").dt.normalize()
    if dates.isna().any():
        problems.append(f"{int(dates.isna().sum())} unreadable dates")

    counts = pd.to_numeric(raw["count"], errors="coerce")
    bad = raw["count"].notna() & (counts.isna() | (counts % 1 != 0))
    if bad.any():
        examples = raw.loc[bad, "count"].head(3).tolist()
        problems.append(f"{int(bad.sum())} counts are not whole numbers: {examples}")

    df = pd.DataFrame({
        "date": dates.astype("datetime64[ns]"),
        "mode": raw["mode"].astype("string").str.strip(),
        "count": counts.mask(bad).astype("Int64"),
    })
    return df.sort_values(["date", "mode"], ignore_index=True), problems


def merge(existing: pd.DataFrame | None, new: pd.DataFrame, since) -> pd.DataFrame:
    """Replace everything on or after `since` with the new pull.

    Running this twice gives the same result (it is idempotent).
    """
    if existing is None or since is None:
        return new
    kept = existing[existing["date"] < pd.Timestamp(since)]
    return pd.concat([kept, new]).sort_values(["date", "mode"], ignore_index=True)


def find_revisions(existing: pd.DataFrame | None, new: pd.DataFrame) -> pd.DataFrame:
    """List counts that changed since the last run."""
    if existing is None or new.empty:
        return pd.DataFrame(columns=["date", "mode", "old_count", "new_count"])
    both = existing.merge(new, on=["date", "mode"], suffixes=("_old", "_new"))
    old, now = both["count_old"], both["count_new"]
    changed = (old.isna() != now.isna()) | (old != now).fillna(False)
    return (both[changed]
            .rename(columns={"count_old": "old_count", "count_new": "new_count"})
            [["date", "mode", "old_count", "new_count"]]
            .reset_index(drop=True))


def _empty() -> pd.DataFrame:
    return pd.DataFrame({"date": pd.Series(dtype="datetime64[ns]"),
                         "mode": pd.Series(dtype="string"),
                         "count": pd.Series(dtype="Int64")})
