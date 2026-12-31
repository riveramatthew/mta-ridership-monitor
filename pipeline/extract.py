"""Extract: page through the API and save each response untouched in raw/."""
import json
import os
from datetime import datetime, timezone

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from pipeline import config


def make_session(backoff: float = 1.0) -> requests.Session:
    """Session that retries rate limits and server errors, with backoff."""
    session = requests.Session()
    token = os.environ.get("SOCRATA_APP_TOKEN")
    if token:
        session.headers["X-App-Token"] = token
    retry = Retry(
        total=5,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.mount("http://", HTTPAdapter(max_retries=retry))
    return session


def extract(since=None, session=None, url=config.API_URL,
            raw_dir=config.RAW_DIR, page_size=config.PAGE_SIZE) -> list[dict]:
    """Return all rows on or after `since` (all rows if None)."""
    session = session or make_session()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = raw_dir / run_id
    run_dir.mkdir(parents=True)

    rows, page = [], 0
    while True:
        # A fixed sort order stops rows moving between pages.
        params = {"$order": "date,mode", "$limit": page_size,
                  "$offset": page * page_size}
        if since is not None:
            params["$where"] = f"date >= '{since.isoformat()}'"
        response = session.get(url, params=params, timeout=config.TIMEOUT_SECONDS)
        response.raise_for_status()
        (run_dir / f"page_{page + 1:04d}.json").write_bytes(response.content)
        batch = response.json()
        rows.extend(batch)
        page += 1
        if len(batch) < page_size:
            break

    manifest = {"run_id": run_id, "url": url, "pages": page, "rows": len(rows),
                "since": since.isoformat() if since else None}
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return rows
