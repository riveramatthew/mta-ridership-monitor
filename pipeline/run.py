"""Run the pipeline:  python -m pipeline.run  [--full]

Exit code 0 = published, 1 = critical check failed, curated file untouched.
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from pipeline import config
from pipeline.clean import clean, find_revisions, merge
from pipeline.extract import extract
from pipeline.validate import freshness, has_critical, validate


def pull_start(existing):
    """14 days before the last real count of the slowest mode.

    Counting back from today would miss late counts whenever a series
    falls more than 14 days behind.
    """
    if existing is None:
        return None
    last_real = existing.dropna(subset=["count"]).groupby("mode")["date"].max()
    return (last_real.min() - timedelta(days=config.LOOKBACK_DAYS)).date()


def run(full=False, today=None, extract_fn=extract) -> int:
    today = today or datetime.now(ZoneInfo(config.TIMEZONE)).date()
    existing = (pd.read_parquet(config.CURATED_FILE)
                if config.CURATED_FILE.exists() else None)
    since = None if full else pull_start(existing)

    print(f"Extract: {'full history' if since is None else f'since {since}'}")
    new, problems = clean(extract_fn(since))
    merged = merge(existing, new, since)
    results = validate(merged, problems, today)
    failed = has_critical(results)
    revisions = find_revisions(existing, new)

    report = {
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "published": not failed,
        "pulled_since": since.isoformat() if since else None,
        "rows_pulled": len(new),
        "rows_total": len(merged),
        "counts_revised": len(revisions),
        "checks": results,
        "freshness": freshness(merged, today),
    }
    config.REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.REPORT_FILE.write_text(json.dumps(report, indent=2))

    for r in results:
        print(f"  {r['status'].upper():<9}{r['check']:<17}{r['message']}")
        for line in r["details"][:10]:
            print(f"             - {line}")

    if failed:
        print("FAILED: curated file was not changed")
        return 1

    if len(revisions):
        revisions.insert(0, "found_on", today.isoformat())
        revisions.to_csv(config.REVISIONS_FILE, mode="a", index=False,
                         header=not config.REVISIONS_FILE.exists())
    # Write to a temporary file first, so a crash can't leave half a file.
    config.CURATED_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = config.CURATED_FILE.with_suffix(".tmp")
    merged.to_parquet(temp, index=False)
    temp.replace(config.CURATED_FILE)
    print(f"Published {len(merged):,} rows ({len(revisions)} revised counts)")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true",
                        help="re-pull the full history")
    sys.exit(run(full=parser.parse_args().full))
