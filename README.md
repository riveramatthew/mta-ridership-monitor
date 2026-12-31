# MTA Ridership Data Quality Monitor

A small daily pipeline that pulls the MTA's
[Daily Ridership and Traffic](https://data.ny.gov/d/sayj-mze2) dataset, checks it
for quality problems, and shows the results in a dashboard.

Independent project, not an official MTA product.

## What it found (December 30, 2026)

- **Congestion pricing data was 10 days old, but looked 7 days old.** Rows were
  published through December 23, but the last actual count was December 20.
- **The metadata lists the data as "Weekdays", but it covers every day,** weekends
  included.
- **39 counts are missing.** 32 are Staten Island Railway weekends in 2020 and 2021.

Details and queries: [Findings](docs/findings.md)

![Data quality tab](docs/dashboard.png)

## How it works

```
data.ny.gov API -> raw/ (untouched JSON) -> clean -> validate -> curated/ (Parquet) -> dashboard
                                                        |
                                                        +-> reports/quality_report.json
```

If a critical check fails, the run exits with an error and the last good
curated file stays in place.

## Run it

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
python -m pipeline.run             # first run pulls the full history
streamlit run dashboard.py
```

An app token is free and avoids shared rate limits. Create one by signing in at
data.ny.gov, then set it before running:

```bash
export SOCRATA_APP_TOKEN=your_token   # PowerShell: $env:SOCRATA_APP_TOKEN="your_token"
```

## Run it daily on GitHub

1. Push this folder to a GitHub repository.
2. Under Settings > Secrets and variables > Actions, add `SOCRATA_APP_TOKEN`.
3. Open the Actions tab and start "Daily ridership pipeline" once by hand.

Each run commits the new data and report. A failed run opens a GitHub issue.

## Checks

| Check | Fails the run? |
|---|---|
| Columns, dates and counts convert cleanly | Yes |
| One row per date and mode | Yes |
| Modes match the expected list | Yes |
| No negative counts | Yes |
| No missing dates inside a series | Yes |
| No future dates | Yes |
| Missing counts: documented, recent or unexplained | No, warns |
| Age of the last real count, by mode | Warns, then fails past the limit |

Limits are set in `pipeline/config.py`.

## Design choices

- **Freshness uses the last real count, not the last row.** The source can publish
  a row with an empty count, which makes a late series look current.
- **The re-pull starts 14 days before the slowest mode's last real count.** Counting
  back from today would miss late values when a series falls far behind.
- **Reruns are safe.** Each run replaces the whole re-pulled window, so running twice
  gives the same result. Changed counts are logged in `reports/revisions.csv`.
- **SODA 2.1 endpoint.** It is still supported and needs no login. Moving to SODA3
  would only change `pipeline/extract.py`.

## Documentation

These follow the sections in New York State's
[Data Asset Submission Guide](https://data.ny.gov/d/c3zp-wr9j), version 5.0. An actual
submission would need them as accessible PDFs, plus a signed approval form.

- [Overview](docs/overview.md)
- [Data dictionary](docs/data_dictionary.md)
- [Metadata](docs/metadata.md)
- [Findings](docs/findings.md)
