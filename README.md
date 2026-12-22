# LEADFORGE AI

Evidence-first lead discovery, enrichment, verification and email reporting.

Lead quality is evidence-based, not guaranteed. A public listing is not proof that a person is reachable. LEADFORGE keeps discovery, website, email syntax and MX checks separate; it never labels an untested address as verified.

## Features
- Discover real businesses through Tavily or SerpAPI public search.
- Extract public source URLs, business names, domains and emails actually present in search evidence. Never guess an email.
- Optional AI categorization using OpenAI, Anthropic or Gemini.
- Verify website reachability, email syntax and domain MX records.
- Deduplicate leads and preserve source evidence.
- SQLite by default; PostgreSQL supported through DATABASE_URL.
- CSV export and SMTP email reports.
- FastAPI dashboard, Docker and GitHub Actions.

## Quick start
1. Copy .env.example to .env and add search provider key and optional SMTP / AI keys.
2. Install Python 3.11+ and run:
   python -m venv .venv
   .venv\Scripts\Activate.ps1 (Windows PowerShell)
   pip install -r requirements.txt
   uvicorn app.main:app --reload
3. Open http://127.0.0.1:8000

## Providers
Set SEARCH_PROVIDER=tavily with TAVILY_API_KEY, or SEARCH_PROVIDER=serpapi with SERPAPI_API_KEY. Without a provider key, search returns a clear configuration error; no sample prospects are fabricated.

AI is optional. Set AI_PROVIDER=openai|anthropic|gemini and the matching API key. AI may classify supplied evidence but cannot invent evidence or change verification status.

## Verification states
- discovered: returned by public search.
- website_ok: website responded successfully.
- email_syntax_ok: address format passed.
- mx_ok: email domain publishes MX records.
- verified_contact: public contact evidence + reachable website + valid syntax + MX all passed. This still does not prove mailbox ownership or delivery.
- unverified: one or more checks failed or evidence is incomplete.

SMTP mailbox probing is intentionally disabled: it is unreliable and can be abusive.

## API
- GET /api/health
- GET /api/config/status
- POST /api/leads/run JSON {"category":"marketing agencies","location":"Lahore, Pakistan","limit":20,"send_email":false}
- GET /api/leads?status=verified_contact
- GET /api/leads/export.csv
- POST /api/reports/email

## Security and responsible use
Keep .env private. Never commit API keys, SMTP passwords or tokens. Set APP_SECRET before production use. Deploy behind HTTPS, use persistent storage and backups, and respect provider terms, robots.txt, privacy law and opt-out requests. Collect business contact details published for professional contact only. Email reporting sends a report to the configured recipient; it is not a bulk outreach sender.

## Docker
docker compose up --build. Configure environment variables in .env first.
