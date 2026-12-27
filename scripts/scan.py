"""Polite, conservative discovery. Never publishes an unreviewed offer."""
from __future__ import annotations

import hashlib
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from common import CANDIDATES, SOURCES, STATUS, load, save, source_for_url, utcnow

AGENT = "DealBariDiscovery/0.1 (polite public-offer monitor)"
PATTERN = re.compile(r"\b(?:sales?|offers?|deals?|discounts?|clearance|promotions?|promo|coupons?|giveaways?|buy\s*1\s*get\s*1|bogo)\b|\d{1,2}%\s*off|ছাড়|অফার|ডিসকাউন্ট|ফ্রি", re.I)
MAX_BYTES = 1_500_000


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.current_href = None
        self.text = []
        self.ignore = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignore += 1
        if tag == "a" and not self.ignore:
            self.current_href = dict(attrs).get("href")
            self.text = []

    def handle_data(self, data):
        if self.current_href and not self.ignore:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.current_href:
            label = " ".join(" ".join(self.text).split())[:180]
            if label:
                self.links.append((self.current_href, label))
            self.current_href = None
            self.text = []
        if tag in ("script", "style") and self.ignore:
            self.ignore -= 1


def fetch(url, limit=MAX_BYTES):
    request = Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,text/plain;q=0.9"})
    with urlopen(request, timeout=15) as response:
        kind = response.headers.get("Content-Type", "").lower()
        if "html" not in kind and "text/plain" not in kind:
            raise ValueError("Unsupported content type")
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError("Response exceeded size limit")
        return response.geturl(), body.decode(response.headers.get_content_charset() or "utf-8", "replace")


def allowed_by_robots(url):
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    final, text = fetch(robots_url, limit=200_000)
    if urlparse(final).netloc != parsed.netloc or "<html" in text[:1000].lower():
        raise ValueError("No valid robots.txt; source needs manual review")
    parser = RobotFileParser()
    parser.parse(text.splitlines())
    if not parser.can_fetch(AGENT, url):
        raise ValueError("Disallowed by robots.txt")


def normalized(url):
    p = urlparse(url)
    queries = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith(("utm_", "fbclid", "gclid"))]
    return urlunparse((p.scheme, p.netloc.lower(), p.path.rstrip("/") or "/", "", urlencode(queries), ""))


def find_candidates(source, html, final_url, offer_listing=False):
    parser = Links()
    parser.feed(html)
    matches, seen = [], set()
    # A curated offers listing's product cards are more useful than its generic
    # sale navigation, brand filters, and footer links.
    product_links = offer_listing and any(urlparse(urljoin(final_url, href)).path.startswith(("/product/", "/products/")) for href, _ in parser.links)
    for href, label in parser.links:
        absolute = normalized(urljoin(final_url, href))
        if not source_for_url(absolute, source):
            continue
        if absolute in seen or absolute == normalized(final_url):
            continue
        # On a specifically approved sale/offers listing, product links are
        # potential candidates even if the product title contains no sale word.
        product = urlparse(absolute).path.startswith(("/product/", "/products/"))
        if product_links:
            if not product:
                continue
        elif not PATTERN.search(label + " " + urlparse(absolute).path.replace("-", " ")):
            continue
        seen.add(absolute)
        matches.append({"url": absolute, "title": label})
        if len(matches) >= 15:
            break
    return matches


def run():
    sources = load(SOURCES, [])
    existing = load(CANDIDATES, [])
    by_id = {item["id"]: item for item in existing}
    old_status = load(STATUS, {"sources": {}})
    statuses = old_status.get("sources", {})
    now = utcnow()
    added = 0
    for source in sources:
        if source.get("mode") != "auto":
            continue
        sid = source["id"]
        try:
            found = []
            # One homepage plus at most two explicitly allowlisted offer pages.
            targets = [(source["scan_url"], False)] + [(url, True) for url in source.get("offer_listing_urls", [])[:2]]
            for url, offer_listing in targets:
                if not source_for_url(url, source):
                    raise ValueError("Scan URL is not on the official domain")
                allowed_by_robots(url)
                final, html = fetch(url)
                if not source_for_url(final, source):
                    raise ValueError("Redirected outside approved domain")
                found.extend(find_candidates(source, html, final, offer_listing=offer_listing))
            for match in found:
                cid = hashlib.sha256((sid + "|" + match["url"]).encode()).hexdigest()[:14]
                if cid in by_id:
                    if by_id[cid]["state"] == "pending":
                        by_id[cid]["last_seen_at"] = now
                    continue
                if len(by_id) >= 500:
                    break
                by_id[cid] = {"id": cid, "source_id": sid, "brand": source["name"],
                              "title": match["title"], "url": match["url"],
                              "state": "pending", "first_seen_at": now, "last_seen_at": now}
                added += 1
            statuses[sid] = {"state": "checked", "last_checked_at": now,
                             "message": f"Checked; {len(found)} potential offer links found."}
            print(f"{source['name']}: {len(found)} possible links")
        except (HTTPError, URLError, ValueError, TimeoutError, UnicodeError) as exc:
            statuses[sid] = {"state": "needs_attention", "last_checked_at": now,
                             "message": str(exc)[:180]}
            print(f"{source['name']}: needs attention: {exc}", file=sys.stderr)
    save(CANDIDATES, sorted(by_id.values(), key=lambda c: c["first_seen_at"], reverse=True))
    save(STATUS, {"last_scan_at": now, "last_scan_summary": f"Checked approved automatic sources; {added} new review candidates.", "sources": statuses})
    print(f"Added {added} candidates. No deals are published automatically.")


if __name__ == "__main__":
    run()
