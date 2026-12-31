"""Tests use made-up counts served by a fake API. No network needed."""
import json
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest

from pipeline import config, run as runner
from pipeline.clean import clean, find_revisions, merge
from pipeline.extract import extract, make_session
from pipeline.validate import has_critical, validate

TODAY = date(2026, 12, 30)


def make_rows(end=date(2026, 12, 28), congestion_end=date(2026, 12, 23)):
    rows = []
    for mode, rule in config.MODES.items():
        last = congestion_end if "Entries" in mode else end
        for i in range((last - rule["start"]).days + 1):
            day = rule["start"] + timedelta(days=i)
            rows.append({"date": f"{day}T00:00:00.000", "mode": mode,
                         "count": str(1000 + i % 7)})
    return sorted(rows, key=lambda r: (r["date"], r["mode"]))


def drop_count(rows, mode, *days):
    for r in rows:
        if r["mode"] == mode and r["date"][:10] in days:
            r.pop("count", None)
    return rows


def status_of(rows, check, today=TODAY):
    df, problems = clean(rows)
    found = {r["check"]: r for r in validate(df, problems, today)}
    return found[check]


@pytest.fixture
def api():
    state = {"rows": make_rows(), "fail_next": 0, "calls": 0, "tokens": []}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            state["calls"] += 1
            state["tokens"].append(self.headers.get("X-App-Token"))
            if state["fail_next"]:
                state["fail_next"] -= 1
                self.send_response(503)
                self.end_headers()
                return
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            rows = state["rows"]
            if "$where" in q:
                since = q["$where"].split("'")[1]
                rows = [r for r in rows if r["date"][:10] >= since]
            start = int(q["$offset"])
            body = json.dumps(rows[start:start + int(q["$limit"])]).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{server.server_port}/"
    yield state
    server.shutdown()


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CURATED_FILE", tmp_path / "curated/data.parquet")
    monkeypatch.setattr(config, "REPORT_FILE", tmp_path / "reports/report.json")
    monkeypatch.setattr(config, "REVISIONS_FILE", tmp_path / "reports/revisions.csv")
    return tmp_path


# Extract
def test_paging_gets_every_row_and_saves_raw(api, tmp_path):
    rows = extract(url=api["url"], raw_dir=tmp_path, page_size=5000)
    assert rows == api["rows"]
    saved = [r for p in sorted(tmp_path.glob("*/page_*.json"))
             for r in json.loads(p.read_bytes())]
    assert saved == api["rows"]


def test_page_boundary(api, tmp_path):
    api["rows"] = api["rows"][:20]
    assert len(extract(url=api["url"], raw_dir=tmp_path, page_size=10)) == 20


def test_retries_and_sends_token(api, tmp_path, monkeypatch):
    monkeypatch.setenv("SOCRATA_APP_TOKEN", "abc")
    api["fail_next"] = 2
    rows = extract(url=api["url"], raw_dir=tmp_path, session=make_session(backoff=0),
                   page_size=50000)
    assert len(rows) == len(api["rows"])
    assert api["calls"] == 3
    assert set(api["tokens"]) == {"abc"}


# Clean
def test_types_and_nulls():
    df, problems = clean([{"date": "2026-01-01T00:00:00.000", "mode": "Bus", "count": "5"},
                          {"date": "2026-01-02T00:00:00.000", "mode": "Bus"}])
    assert problems == []
    assert df["count"].dtype == "Int64"
    assert df["count"].isna().tolist() == [False, True]


@pytest.mark.parametrize("rows", [
    [],
    [{"date": "2026-01-01", "mode": "Bus"}],
    [{"date": "2026-01-01", "mode": "Bus", "count": "abc"}],
    [{"date": "2026-01-01", "mode": "Bus", "count": "1.5"}],
    [{"date": "nope", "mode": "Bus", "count": "1"}],
    [{"date": "2026-01-01", "mode": "Bus", "count": "1", "new": "x"}],
])
def test_format_problems_are_reported(rows):
    assert clean(rows)[1]


# Validate
def test_good_data_has_no_critical():
    df, problems = clean(make_rows())
    assert not has_critical(validate(df, problems, TODAY))


def test_critical_checks():
    rows = make_rows()
    assert status_of(rows + [rows[0]], "duplicates")["status"] == "critical"
    assert status_of(rows + [{**rows[0], "mode": "Ferry"}], "modes")["status"] == "critical"
    assert status_of([r for r in rows if r["mode"] != "SIR"], "modes")["status"] == "critical"
    assert status_of(rows[:-1] + [{**rows[-1], "count": "-1"}],
                     "negative_counts")["status"] == "critical"
    gap = [r for r in rows if not (r["mode"] == "Bus" and r["date"] < "2020-03-02")]
    assert status_of(gap, "missing_dates")["status"] == "critical"
    assert status_of(rows, "future_dates", date(2026, 12, 1))["status"] == "critical"


def test_nulls_are_sorted_into_groups():
    rows = drop_count(make_rows(), "SIR", "2021-03-13")            # known weekend
    assert status_of(rows, "nulls")["status"] == "info"
    rows = drop_count(rows, "SIR", "2021-03-15")                   # weekday, not known
    rows = drop_count(rows, "Bus", "2026-12-26")                   # recent
    found = status_of(rows, "nulls")
    assert found["status"] == "warning"
    assert "1 documented, 1 recent, 1 unexplained" in found["message"]


def test_freshness_ignores_rows_without_a_count():
    rows = drop_count(make_rows(), "CRZ Entries", "2026-12-21", "2026-12-22", "2026-12-23")
    details = status_of(rows, "freshness")["details"]
    assert any("CRZ Entries: last count 2026-12-20, 10 days old" in d for d in details)


def test_very_old_data_is_critical():
    assert status_of(make_rows(), "freshness", date(2027, 2, 1))["status"] == "critical"


def test_mode_with_no_counts_at_all_is_critical():
    rows = make_rows()
    for r in rows:
        if r["mode"] == "SIR":
            r.pop("count")
    found = status_of(rows, "freshness")
    assert found["status"] == "critical"
    assert "SIR: no counts at all" in found["details"]


# Merge and full run
def test_merge_is_idempotent():
    df, _ = clean(make_rows())
    since = date(2026, 12, 1)
    new = df[df["date"] >= pd.Timestamp(since)]
    once = merge(df, new, since)
    pd.testing.assert_frame_equal(once, df)
    pd.testing.assert_frame_equal(merge(once, new, since), once)


def test_revisions_include_filled_nulls():
    old, _ = clean([{"date": "2026-01-01", "mode": "Bus", "count": "1"},
                    {"date": "2026-01-01", "mode": "SIR"},
                    {"date": "2026-01-01", "mode": "BT", "count": "9"}])
    new, _ = clean([{"date": "2026-01-01", "mode": "Bus", "count": "2"},
                    {"date": "2026-01-01", "mode": "SIR", "count": "3"},
                    {"date": "2026-01-01", "mode": "BT", "count": "9"}])
    assert sorted(find_revisions(old, new)["mode"]) == ["Bus", "SIR"]


def test_end_to_end(api, paths):
    def fetch(since):
        return extract(since, url=api["url"], raw_dir=paths / "raw")

    drop_count(api["rows"], "CRZ Entries", "2026-12-23")
    assert runner.run(today=TODAY, extract_fn=fetch) == 0
    first = pd.read_parquet(config.CURATED_FILE)

    # A late count arrives and is picked up by the re-pull.
    api["rows"] = make_rows()
    assert runner.run(today=TODAY, extract_fn=fetch) == 0
    report = json.loads(config.REPORT_FILE.read_text())
    assert report["counts_revised"] == 1
    assert report["pulled_since"] == "2026-12-08"
    good = pd.read_parquet(config.CURATED_FILE)
    assert len(good) == len(first)

    # Bad data fails the run and leaves the curated file alone.
    api["rows"].append(api["rows"][-1])
    assert runner.run(today=TODAY, extract_fn=fetch) == 1
    pd.testing.assert_frame_equal(pd.read_parquet(config.CURATED_FILE), good)
    assert not json.loads(config.REPORT_FILE.read_text())["published"]
