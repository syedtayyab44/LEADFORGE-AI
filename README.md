# LEADFORGE AI

No-key business lead discovery, public-contact extraction and evidence-first verification.

LEADFORGE uses DuckDuckGo's public HTML search endpoint by default. No Tavily, SerpAPI, OpenAI, Anthropic or Gemini key is required. Public search engines may rate-limit automated traffic; a temporary empty/error result does not mean there are no matching businesses.

## Features
- Discover businesses by category, country, city, region and keywords.
- Search public web results without paid search API keys.
- Crawl each discovered official website and up to three same-domain contact/about pages, respecting the site's robots.txt rules.
- Extract only publicly published role-based email addresses and phone numbers; never guess contact details.
- Keep directory/social-only businesses as unverified prospects when they have no official website, with the listing retained as source evidence.
- Check website reachability, email syntax and domain MX separately.
- Deduplicate by business domain and preserve source/evidence.
- SQLite locally; PostgreSQL supported through DATABASE_URL.
- CSV export and optional SMTP email reports.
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

## Search reliability
The default search adapter parses DuckDuckGo's public HTML results and normalizes its redirect URLs. This is a best-effort integration, not a guaranteed search API. If the public endpoint blocks or throttles traffic, wait and retry or use a self-hosted metasearch service in a future deployment.

## Verification states
- `website_ok`: the business website responded successfully.
- `email_syntax_ok`: a publicly published email passed syntax validation.
- `mx_ok`: the email domain publishes MX records.
- `verified_contact`: published contact evidence + reachable website + valid syntax + MX all passed. This does not prove mailbox ownership or deliverability.
- `unverified`: one or more checks failed or evidence is incomplete.

A business with no public email can still be a useful prospect; its contact status remains unverified. Phone numbers are extracted only when visible on public pages. SMTP mailbox probing is intentionally disabled.

## API
- `GET /api/health`
- `POST /api/leads/run` with category, country, city, region, keywords, limit and send_email.
- `GET /api/leads?status=verified_contact`
- `GET /api/leads/export.csv`
- `POST /api/reports/email`

## Configuration
Only optional SMTP report delivery needs credentials. Set `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` and `REPORT_RECIPIENT` if email reports are required. Search itself has no key configuration.

For persistent production storage, set `DATABASE_URL` to a managed PostgreSQL connection string. Vercel's local `/tmp` SQLite storage is ephemeral and should not be treated as a permanent database.

## Security and responsible use
Keep credentials out of source control. Set a strong `APP_SECRET` before production use. Deploy behind HTTPS, use persistent storage and backups, respect provider terms, robots.txt, privacy law and opt-out requests, and collect business contact details published for professional contact only. Email reporting sends reports to the configured recipient; it is not a bulk outreach sender.

## Docker
Run `docker compose up --build`. Configure only the optional SMTP and database environment variables you need.
