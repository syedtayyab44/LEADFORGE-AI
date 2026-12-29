# LEADFORGE Blood core

This package contains the deterministic lead-evidence and opportunity scoring
rules in Blood. The existing FastAPI application remains the web/API layer;
this module is the first isolated Blood component so the current Vercel
deployment and Python integrations are not broken by a wholesale rewrite.

## Toolchain

Pinned to Blood 0.0.26 (pre-alpha). Install the official toolchain for your
platform, then from the repository root run:

```sh
blood --version
blood check blood
blood test blood
blood lint blood
```

## Scope

- Evidence score: 35 reachable official website, 30 official-site email with
  valid syntax and MX, 15 phone published on official site, 10 retained public
  source, and 10 official contact-page evidence.
- Strict contact label: requires a reachable official website and an email
  found on that site with valid syntax and MX.
- Email status: explicitly says `mx_ok_mailbox_not_checked`; MX does not prove
  a mailbox exists or that delivery will succeed.
- Opportunity score: prioritizes missing website/contact information. It is
  not a revenue, conversion, or sales-likelihood prediction.

Blood is currently pre-alpha and has known ownership-checker gaps. This
component intentionally contains no cryptography, TLS, scraping, or network
code. The Python service remains authoritative until this package is built,
tested, and integrated through a stable interface.
