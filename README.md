# LEADFORGE AI

Evidence-first business prospect discovery, public-contact extraction and opportunity prioritization — without paid search or AI API keys.

LEADFORGE searches DuckDuckGo's public HTML endpoint and falls back to Bing RSS. Public search engines may rate-limit automated traffic; an empty/error result does not mean there are no matching businesses.

## What it does

- Discover businesses by B2B, B2C or combined market, industry, country-specific city selector and custom keywords. City choices are filtered automatically when the country changes; unlisted cities can be entered manually.
- Target an Ideal Customer Profile using employee-range, publicly reported revenue-range, company-type, buyer-role and use-case search criteria.
- Search public web results without Tavily, SerpAPI, OpenAI, Anthropic or Gemini credentials.
- Crawl an official website and up to three same-domain contact/about pages, respecting the site's robots.txt rules.
- Extract publicly published role-based email addresses and visible phone numbers; never guess contact details.
- Record a company LinkedIn URL only when it is linked from the business's own website; LinkedIn itself is not scraped.
- Keep directory/social-only businesses as unverified prospects, with the listing retained as source evidence.
- Check website HTTP reachability, email syntax and domain MX independently.
- Explicitly mark mailbox existence and phone ownership as not checked.
- Deduplicate prospects and retain source/evidence for manual review.
- Provide separate evidence-coverage and digital-gap opportunity scores with explanations.
- Filter prospects, sort by opportunity/evidence/confidence/company and export CSV with verification/source fields.
- Show dashboard totals, unique companies, website/email coverage, search activity, duplicate skips and city/industry/country breakdowns.
- Store locally in SQLite; PostgreSQL is supported through DATABASE_URL.
- Optional SMTP email reports (disabled by default).
- Responsive FastAPI dashboard, Docker and GitHub Actions CI.

## Quick start

1. Install Python 3.11+.
2. Create and activate a virtual environment:
   ~~~powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ~~~
3. Open http://127.0.0.1:8000.

No search or AI API key setup is required.

## Scoring

**Evidence score** measures captured evidence only:
- +35 reachable official website.
- +30 official-site email with valid syntax and MX records.
- +15 phone published on the official website (ownership is not checked).
- +10 retained public search source.
- +10 official contact/about-page evidence.

**Opportunity score** prioritizes digital/contact gaps; it is not a conversion or revenue prediction. It increases when a prospect has no reachable website or public contact details. Review the evidence before contacting a prospect.

## Verification states and limitations

- website_status: HTTP reachability and response code. A live page does not certify business identity.
- email_status: syntax and DNS MX checks are separate.
- mx_ok_mailbox_not_checked: MX exists, but mailbox existence, inbox placement and deliverability have not been verified.
- phone_status: a number was found on the official site; ownership and line status are not checked.
- linkedin_status: records a company profile link only when discovered on the company's website; the LinkedIn site is not scraped.
- verified_contact: official-site email evidence + reachable website + valid syntax + MX all passed. It does not mean mailbox ownership, consent or deliverability is verified.
- Employee count, revenue, company type and buyer role currently act as search-target filters. They are not populated as independently confirmed company attributes unless a future licensed enrichment source is added.
- City/region shown in the prospect list are the user's search target, not an independently confirmed company address.

No contact details are guessed. Directory-only prospects remain unverified. Search-result snippets are retained as evidence, not treated as official-site contact proof.

Outbound website checks reject localhost, private, and non-HTTP destinations. Every HTTP redirect is revalidated before the crawler follows it, reducing server-side request forgery (SSRF) exposure.

## API

- GET /api/health — service health, version and configured storage type.
- GET /api/locations/cities?country=Pakistan — country-specific city options.
- GET /api/stats — totals, coverage, duplicate/search-run metrics and grouped breakdowns.
- POST /api/leads/run — discover with market_type, category, country, city, region, employee_range, revenue_range, company_type, buyer_role, use_case, keywords, limit and optional send_email.
- GET /api/leads — filter by status, category, country, city, market_type, employee_range, revenue_range and text query.
- GET /api/leads/export.csv — export all saved prospects or apply the same filters as /api/leads.
- POST /api/reports/email — send an optional configured SMTP report.

## Search reliability

The default adapter parses DuckDuckGo public HTML results and normalizes redirect URLs. Bing RSS is used as a fallback. This is a best-effort integration, not a guaranteed search API. If public endpoints block or throttle traffic, retry later or use a licensed search provider.

## Configuration and production storage

Search itself requires no API key. Email reports are optional and disabled by default. To enable them, set SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM and REPORT_RECIPIENT.

For persistent production storage, set DATABASE_URL to a managed PostgreSQL connection string. Vercel's local /tmp SQLite storage is ephemeral and must not be treated as permanent storage. The /api/health endpoint reports the active storage mode.

Set a strong APP_SECRET before production use. Deploy behind HTTPS, use persistent storage and backups, respect provider terms, robots.txt, privacy law and opt-out requests, and collect business contact details published for professional contact only. Email reporting sends reports to the configured recipient; it is not a bulk outreach sender.

## Compliance notes

This project provides workflow safeguards, not legal advice. For each market, assess lawful basis, notice/transparency, data minimization, retention, access/deletion requests, and channel-specific marketing rules. CAN-SPAM, UK GDPR/PECR and other national laws have different requirements; do not assume B2B contact data is automatically exempt.

## Future enrichment integrations

Reliable employee/revenue attributes, named decision-makers, direct dials, mailbox verification and consent status require suitable licensed data sources, provider credentials or manual review. The current free search engine must not claim these fields are verified.

## Docker

Run docker compose up --build. Configure only the optional SMTP and database environment variables you need.


## Polyglot intelligence layer

The `polyglot/` directory adds language-specific components around one shared,
evidence-first scoring contract: Rust and C++ native scoring, JavaScript client
helpers, R analytics, Julia batch ranking, Java and Scala JVM components, and
Lisp/Prolog explainable rules. Python remains the API and data orchestration
runtime; Blood remains an isolated scoring implementation with its own CI.

Mojo is an experimental accelerator prototype and is not yet compiler-verified.
Neuralese and Gibberlink are documented as research/protocol concepts, not
general-purpose programming languages or production runtimes. See
[polyglot/README.md](polyglot/README.md) for responsibilities and run commands.

## Blood scoring core

The deterministic evidence and opportunity scoring rules are also implemented as a focused Blood package in `blood/`. The FastAPI service remains the current web/API runtime; the Blood module has its own pinned-toolchain CI checks and regression tests. See [blood/README.md](blood/README.md). Blood is pre-alpha, so this is an isolated migration step rather than a production runtime replacement.
