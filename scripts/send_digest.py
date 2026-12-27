"""Send a daily Brevo *marketing campaign* for newly published verified offers."""
from __future__ import annotations

import html
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from common import DEALS, ROOT, date_or_none, https_url, load, save

LOG = ROOT / "data" / "digest_log.json"
BASE = "https://api.brevo.com/v3"


def api(method, path, key, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(BASE + path, body, headers={"api-key": key, "Content-Type": "application/json", "Accept": "application/json"}, method=method)
    try:
        with urlopen(request, timeout=25) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except HTTPError as error:
        detail = error.read(400).decode("utf-8", "replace")
        raise RuntimeError(f"Brevo HTTP {error.code}: {detail}") from None


def already_created_today(key, name):
    # Check Brevo before creating, including after a previous run sent but failed to commit its log.
    for offset in range(0, 1000, 100):
        query = urlencode({"limit": 100, "offset": offset, "sort": "desc"})
        result = api("GET", "/emailCampaigns?" + query, key)
        campaigns = result.get("campaigns", [])
        if any(item.get("name") == name for item in campaigns):
            return True
        if len(campaigns) < 100:
            return False
    # Fail closed rather than risk duplicate sending in a very large account.
    raise RuntimeError("Unable to check all campaigns for duplicate; stopping")


def active(deal, now):
    end = date_or_none(deal.get("expires_at"))
    if end and end < now.date():
        return False
    if not end and datetime.fromisoformat(deal["verified_at"].replace("Z", "+00:00")) < now - timedelta(hours=48):
        return False
    return True


def markup(items, site):
    rows = []
    for d in items:
        safe_url = html.escape(d["url"], quote=True)
        note = "End date not stated" if not d.get("expires_at") else "Ends " + d["expires_at"]
        code = f" · Code: <strong>{html.escape(d['code'])}</strong>" if d.get("code") else ""
        details = f"<p>{html.escape(d['details'])}</p>" if d.get("details") else ""
        rows.append(f'<article style="padding:18px 0;border-bottom:1px solid #e6e1d8"><small>{html.escape(d["brand"])} · {html.escape(note)}{code}</small><h2 style="font-size:20px;margin:8px 0"><a href="{safe_url}">{html.escape(d["title"])}</a></h2>{details}</article>')
    return f'''<!doctype html><html><body style="font:16px/1.5 Arial,sans-serif;color:#172329;max-width:640px;margin:auto;padding:28px"><h1>Today's DealBari finds</h1><p>Verified offers, linked directly to their original sources. Check the brand's latest terms before purchasing.</p>{''.join(rows)}<p><a href="{html.escape(site, quote=True)}">Browse all active offers</a></p><hr><p style="font-size:13px">You signed up for daily deal updates. <a href="{{{{ unsubscribe }}}}">Unsubscribe</a></p></body></html>'''


def main():
    key = os.getenv("BREVO_API_KEY", "")
    list_id = os.getenv("BREVO_LIST_ID", "")
    sender = os.getenv("BREVO_SENDER_EMAIL", "")
    site = os.getenv("PUBLIC_SITE_URL", "")
    if not (key and list_id.isdigit() and "@" in sender and https_url(site)):
        print("Digest not configured: set BREVO_API_KEY, BREVO_LIST_ID, BREVO_SENDER_EMAIL, PUBLIC_SITE_URL.")
        return 0
    now = datetime.now(timezone.utc)
    dhaka_date = (now + timedelta(hours=6)).date().isoformat()
    name = "DealBari daily " + dhaka_date
    log = load(LOG, {})
    if dhaka_date in log:
        print("Already sent or reserved today; stopping.")
        return 0
    if already_created_today(key, name):
        print("Campaign already exists in Brevo for today; stopping to prevent duplicate delivery. Inspect Brevo if it is still a draft.")
        return 0
    sent_ids = set(log.get("sent_deal_ids", []))
    fresh = [d for d in load(DEALS, []) if d["id"] not in sent_ids and active(d, now)]
    fresh.sort(key=lambda d: d["published_at"], reverse=True)
    fresh = fresh[:12]
    if not fresh:
        print("No newly published active deals. Skipping email rather than sending an empty digest.")
        return 0
    payload = {"name": name, "subject": f"DealBari: {len(fresh)} new verified {'deal' if len(fresh) == 1 else 'deals'}",
               "sender": {"email": sender, "name": "DealBari"},
               "recipients": {"listIds": [int(list_id)]}, "htmlContent": markup(fresh, site)}
    campaign = api("POST", "/emailCampaigns", key, payload)
    campaign_id = campaign["id"]
    # If send fails, draft remains in Brevo. Reruns stop rather than make another campaign.
    api("POST", f"/emailCampaigns/{campaign_id}/sendNow", key)
    log[dhaka_date] = {"campaign_id": campaign_id, "deal_ids": [d["id"] for d in fresh], "sent_at": now.isoformat()}
    log["sent_deal_ids"] = sorted(sent_ids | {d["id"] for d in fresh})
    save(LOG, log)
    print(f"Sent campaign {campaign_id} with {len(fresh)} deals.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, KeyError) as exc:
        print(f"Digest stopped: {exc}", file=sys.stderr)
        sys.exit(1)
