# DealBari — source-first deal discovery

A free-hostable, dependency-light deal website and operator toolkit. It checks an **allowlist** of official brand sites four times a day, saves possible offer links for human review, publishes approved deals, displays all tracked sites, accepts suggestions via an external form or GitHub Issues, and can send a daily Brevo marketing digest. No unreviewed deal is automatically published.

**What already works:** responsive site, search/filter, source/status display, candidate scanner, editorial approval CLI, expiring-deal display, daily digest code, GitHub Pages workflows, unit tests. **What you must connect:** your own GitHub repo/Pages, an anonymous suggestion form if desired, and Brevo signup + sender/API credentials. Account provisioning is not possible from this repository alone.

## Quick local preview

```bash
cd dealbari
python -m http.server 8000 --directory docs
```

Open `http://localhost:8000`. Before the first real approved deal, an honest empty state is shown. Signup/suggestion forms stay explicitly unconfigured until you connect them. No JavaScript dependencies, build step, or database are needed.

## Publish for free with GitHub Pages

1. Create a **public** GitHub repository named `dealbari` (or any name). Upload these files **including `.github/workflows`**, preserving paths. Make the default branch `main`. Do not add private emails or passwords to the repo.
2. In **Settings → Pages → Build and deployment**, choose **GitHub Actions** as the source. Run **Actions → Publish edited site → Run workflow** once. Your Pages URL will be `https://YOUR-USERNAME.github.io/REPOSITORY/` unless you configure a custom domain.
3. In `docs/config.json`, set `githubRepoUrl` to `https://github.com/YOUR-USERNAME/REPOSITORY`. Keep empty options as empty strings. Changes to files in `docs/` trigger the website publisher.
4. Run **Actions → Check sources and publish site → Run workflow**. It will look for potential links and update source health. Scheduled checks are at UTC `00:17, 06:17, 12:17, 18:17` (Bangladesh `06:17, 12:17, 18:17, 00:17`). GitHub schedules are best-effort and can be delayed or dropped. Scheduled workflows in inactive public repositories can be disabled after 60 days; check Actions periodically.
5. Operator review is a local terminal action (or can be done by a technical helper); commit the changed JSON afterwards. Alternatively edit `docs/data/deals.json` carefully in GitHub's file editor and commit. Avoid publishing unverified submissions.

**Why two publishing workflows?** Commits made by a workflow using GitHub's built-in token may not themselves trigger another Pages deployment; the scan workflow deploys the site directly.

## Manage sources and deals

`docs/data/sources.json` is the public tracked-site list. Every entry requires a unique `id`, `name`, `region`, `category`, `homepage`, `mode`, `notes`, and `scan_url` (the last is blank for manual sources). Start with an official **HTTPS** homepage/offer URL. A source should only be `auto` if checking is allowed by its robots rules/terms; never automate login-protected social pages. The starter list is illustrative; review and tailor it.

```bash
python scripts/scan.py                         # discover links, without publishing
python scripts/manage.py review                 # display pending candidate IDs
python scripts/manage.py approve CANDIDATE_ID --title 'Up to 30% off selected items' --ends 2026-12-31 --details 'Selected items; online only'
python scripts/manage.py reject CANDIDATE_ID
python scripts/manage.py add kay-kraft 'https://www.kaykraft.com/example-offer/' --title 'Verified offer title' --details 'End date not stated'
python scripts/manage.py remove DEAL_ID
python -m unittest discover -s tests -v
```

Use the **actual** candidate ID and original official deal URL. Do not reuse the example date or URL as a real deal. `--ends` is optional when the brand has not published an end date; undated deals disappear from the website and digest after 48 hours unless re-verified. To re-verify, update the deal's `verified_at` timestamp (UTC ISO-8601) in `docs/data/deals.json` after checking the original offer. Dated deals stop showing after their stated Bangladesh calendar day. The CLI prevents a deal whose expiry date is already past in UTC; close-to-midnight edge cases should be checked manually. The scanner never checks checkout validity or infers expiration from arbitrary text.

**Editorial checklist:** official brand identity, live offer URL, genuine price/discount or public code, stated end date or “not stated”, stock/minimum-spend terms, Bangladesh eligibility and shipping for international brands, giveaway entry rules. Reject unclear offers.

`data/candidates.json` is the review queue in the public repository, **not subscriber data**. `docs/data/status.json` is public source health. A 403, bad robots response, or timeout becomes **Needs attention**, never a bypass attempt.

## Connect visitor suggestions

Simplest anonymous approach: make a public Google Form with brand name, official URL, and why it is reputable. Set `suggestionFormUrl` in `docs/config.json` to its public HTTPS form URL. The website will show a link to the form, and responses remain in your private Google Sheet until you approve a source.

Without a Google Form, the site can use the repository's **pre-filled GitHub Issue** flow once `githubRepoUrl` is set. Visitors need GitHub accounts. Or set `contactEmail` for a pre-filled email fallback. The site does **not** directly write public suggestions into `sources.json`; that would allow spam/scam links to be published without review. Turn on issue moderation and check form submissions weekly.

## Connect daily email (Brevo)

1. Make a Brevo account and one list for **confirmed daily-deal subscribers**. Create a signup form with **double opt-in** and minimal fields (email only). At the form's Share step, copy the public iframe `src` URL into `brevoFormEmbedUrl` in `docs/config.json`, or use a hosted public form URL in `brevoHostedFormUrl`. Only one is needed. The site renders a genuine input **inside Brevo's form**, not an unsecured imitation form.
2. Set up and verify a sender. For reliable delivery, authenticate a domain you own with Brevo's DNS instructions; a free GitHub Pages URL is not a sending domain you control. This is the likely non-free requirement. Put an unsubscribe link in campaign HTML (already present as Brevo's `{{ unsubscribe }}` placeholder). Test confirmation and unsubscribe yourself.
3. In your GitHub repo **Settings → Secrets and variables → Actions**: add secret `BREVO_API_KEY`; add variables `BREVO_LIST_ID` (numeric list ID), `BREVO_SENDER_EMAIL` (verified sender), and `PUBLIC_SITE_URL` (full public site URL, including trailing repository path if relevant). Never paste the API key into JSON or a Git commit.
4. Run **Actions → Send daily verified-deals digest → Run workflow** for a test after adding a test-only confirmed contact and one genuine reviewed deal. The action creates a Brevo *marketing campaign*, not a transactional message. It sends only new, active deals; if there are none, it sends nothing. Normal schedule: 09:37 Bangladesh time. Inspect Brevo's send logs and recipients.

**Capacity:** Brevo Free currently allows 300 email sends/day, including account activity. Near that level, pause automation or upgrade/change digest frequency: an oversized campaign may only reach part of the list that day. A failed send can leave a Brevo *draft*; reruns stop when they detect an existing campaign for that date to prevent duplicates, so inspect Brevo rather than blindly retrying.

## File map

- `docs/index.html`, `docs/styles.css`, `docs/app.js` — website, ready for GitHub Pages.
- `docs/data/sources.json` — public watchlist.
- `docs/data/deals.json` — editorially approved offers only.
- `docs/data/status.json` — last scan and per-source health.
- `docs/config.json` — public integration URLs, never API keys.
- `data/candidates.json` — scanner's candidate review queue.
- `data/digest_log.json` — date/campaign/deal IDs to avoid repeat emails; no subscriber addresses.
- `scripts/scan.py`, `scripts/manage.py`, `scripts/send_digest.py` — operator tools.
- `.github/workflows/` — the four-daily scans, site publish, and daily digest.

## Safety and limitations

This is a starter system, **not a general-purpose search engine**. It checks selected pages, not all pages on a domain; pages rendered entirely in JavaScript may produce no usable links. Avoid circumventing robots.txt, logins, or platform restrictions. Facebook/Instagram sources should be manual unless you have permission and an approved API integration. Keep signup data at Brevo, customize `docs/privacy.html` with your operator identity, contact route, actual providers, and update date before going live, obtain explicit opt-in, and consult a qualified adviser for applicable privacy rules. Offers, codes, stock, and regional eligibility can change between checks.
