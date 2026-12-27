"""Operator CLI: list, approve, reject, manually add, remove. No third-party packages."""
import argparse
import hashlib
from datetime import date

from common import CANDIDATES, DEALS, SOURCES, date_or_none, https_url, load, save, source_for_url, utcnow


def sources_by_id():
    return {s["id"]: s for s in load(SOURCES, [])}


def main():
    p = argparse.ArgumentParser(description="DealBari editorial review")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("review", help="Show pending candidates")
    approve = sub.add_parser("approve", help="Approve a discovered candidate")
    approve.add_argument("id")
    manual = sub.add_parser("add", help="Add a manually verified official offer")
    manual.add_argument("source_id")
    manual.add_argument("url")
    reject = sub.add_parser("reject", help="Reject a discovered candidate")
    reject.add_argument("id")
    remove = sub.add_parser("remove", help="Remove a published deal")
    remove.add_argument("id")
    for cmd in (approve, manual):
        cmd.add_argument("--title", required=True)
        cmd.add_argument("--ends", default="", help="YYYY-MM-DD, leave blank if brand has not stated an end date")
        cmd.add_argument("--code", default="")
        cmd.add_argument("--details", default="", help="Conditions, country restrictions or giveaway rules")
        cmd.add_argument("--category", default="", help="Optional deal category")
    args = p.parse_args()
    candidates = load(CANDIDATES, [])
    deals = load(DEALS, [])
    sources = sources_by_id()
    if args.command == "review":
        pending = [c for c in candidates if c["state"] == "pending"]
        for c in pending[:50]:
            print(f"{c['id']} | {c['brand']} | {c['title']}\n  {c['url']}\n  seen: {c['last_seen_at']}")
        print(f"{len(pending)} pending; showing up to 50. Review the actual offer, terms and expiry before approval.")
        return
    if args.command == "remove":
        kept = [d for d in deals if d["id"] != args.id]
        if len(kept) == len(deals):
            p.error("Deal ID not found")
        save(DEALS, kept)
        print("Removed", args.id)
        return
    candidate = next((c for c in candidates if c["id"] == getattr(args, "id", "")), None)
    if args.command == "reject":
        if candidate is None:
            p.error("Candidate ID not found")
        candidate["state"] = "rejected"
        save(CANDIDATES, candidates)
        print("Rejected", args.id)
        return
    if args.command == "approve":
        if candidate is None or candidate["state"] != "pending":
            p.error("Pending candidate ID not found")
        source = sources[candidate["source_id"]]
        url = candidate["url"]
    else:
        source = sources.get(args.source_id)
        if not source:
            p.error("Source ID not found; add the official brand to docs/data/sources.json first")
        url = args.url
    if not https_url(url) or not source_for_url(url, source):
        p.error("Offer URL must be HTTPS on the approved brand domain")
    if not args.title.strip():
        p.error("Title cannot be empty")
    try:
        end = date_or_none(args.ends)
    except ValueError as exc:
        p.error(str(exc))
    if end and end < date.today():
        p.error("The end date is already past (UTC date)")
    deal_id = hashlib.sha256((source["id"] + "|" + url).encode()).hexdigest()[:14]
    if any(d["id"] == deal_id for d in deals):
        p.error("This offer URL has already been published")
    now = utcnow()
    deal = {"id": deal_id, "source_id": source["id"], "brand": source["name"],
            "region": source["region"], "category": args.category or source["category"],
            "title": args.title.strip()[:160], "url": url, "code": args.code.strip()[:80],
            "details": args.details.strip()[:350], "expires_at": args.ends or None,
            "verified_at": now, "published_at": now}
    deals.insert(0, deal)
    save(DEALS, deals)
    if candidate:
        candidate["state"] = "approved"
        save(CANDIDATES, candidates)
    print(f"Published {deal_id}. Check terms and dates regularly.\n{url}")


if __name__ == "__main__":
    main()
