# LEADFORGE AI

Evidence-first business prospect discovery, public-contact extraction and opportunity prioritization — without paid search or AI API keys.

LEADFORGE searches DuckDuckGo's public HTML endpoint and falls back to Bing RSS. Public search engines may rate-limit automated traffic; a temporary empty/error result does not mean there are no matching businesses.

## What it does

- Discover businesses by industry, country, city, region and custom keywords.
- Search public web results without Tavily, SerpAPI, OpenAI, Anthropic or Gemini credentials.
- Crawl an official website and up to three same-domain contact/about pages, respecting the site's robots.txt rules.
- Extract publicly published role-based email addresses and visible phone numbers; never guess contact details.
- Keep directory/social-only businesses as unverified prospects, with the listing retained as source evidence.
- Check website reachability, email syntax and domain MX independently.
- Deduplicate prospects and retain source/evidence for manual review.
- Prioritize prospects with website/contact gaps using a transparent 0–100 heuristic opportunity score.
- Filter the prospect database by status and text, sort by opportunity/confidence/company/date, and export CSV.
- Show dashboard metrics for total prospects, verified contacts, missing websites and public contact coverage.
- Store locally in SQLite; PostgreSQL is supported through DATABASE_URL.
- Optional SMTP email reports (disabled by default).
- Responsive FastAPI dashboard, Docker and GitHub Actions CI.

## Quick start

1. Install Python 3.11+.
2. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .venv\\Scripts\\Activate.ps1
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```
3. Open http://127.0.0.1:8000.

No search or AI API key setup is required.

## Opportunity score

The score is a review-priority heuristic, not a sales prediction:
- Missing official website: +35
- Website not reachable: +22 (when a website exists)
- No public email: +20
- No public phone: +10
- Lower evidence confidence adds up to +10

Scores are capped at 100. Review the source link and evidence before contacting a prospect.

## Verification states

- `website_ok`: the business website responded successfully.
- `email_syntax_ok`: a publicly published email passed syntax validation.
- `mx_ok`: the email domain publishes MX records.
- `verified_contact`: official-site contact evidence + reachable website + valid syntax + MX all passed.
- `unverified`: one or more checks failed or evidence is incomplete.

A syntax/MX check does not prove mailbox ownership or deliverability. A business with no public email can still be a useful prospect; its contact status remains unverified. Directory-only leads are never represented as verified official websites.

## API

- `GET /api/health` — service health and version.
- `GET /api/stats` — dashboard metrics.
- `POST /api/leads/run` — discover prospects with category, country, city, region, keywords, limit and optional send_email.
- `GET /api/leads?status=unverified&q=lahore&sort=opportunity&limit=100` — filter and sort prospects.
- `GET /api/leads/export.csv` — export all saved prospects.
- `POST /api/reports/email` — send an optional configured SMTP report.

## Search reliability

The default adapter parses DuckDuckGo public HTML results and normalizes redirect URLs. Bing RSS is used as a fallback. This is a best-effort integration, not a guaranteed search API. If public endpoints block or throttle traffic, wait and retry or use a self-hosted metasearch service.

## Configuration

Search itself requires no API key. Email reports are optional and disabled by default. To enable them, set `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` and `REPORT_RECIPIENT`.

For persistent production storage, set `DATABASE_URL` to a managed PostgreSQL connection string. Vercel's local `/tmp` SQLite storage is ephemeral and must not be treated as permanent storage.

Set a strong `APP_SECRET` before production use. Deploy behind HTTPS, use persistent storage and backups, respect provider terms, robots.txt, privacy law and opt-out requests, and collect business contact details published for professional contact only. Email reporting sends reports to the configured recipient; it is not a bulk outreach sender.

## Docker

Run `docker compose up --build`. Configure only the optional SMTP and database environment variables you need.
