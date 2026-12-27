"""Shared validation and file utilities. Stdlib only."""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DATA = DOCS / "data"
CANDIDATES = ROOT / "data" / "candidates.json"
SOURCES = DATA / "sources.json"
DEALS = DATA / "deals.json"
STATUS = DATA / "status.json"


def load(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def https_url(value: str) -> bool:
    p = urlparse(value)
    return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password


def source_for_url(url: str, source: dict) -> bool:
    """Offer URLs must be on the approved official domain (or a subdomain)."""
    if not https_url(url):
        return False
    home = urlparse(source["homepage"]).hostname.lower().removeprefix("www.")
    host = urlparse(url).hostname.lower().removeprefix("www.")
    return host == home or host.endswith("." + home)


def date_or_none(value: str | None):
    if not value:
        return None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Date must be YYYY-MM-DD")
    return date.fromisoformat(value)
