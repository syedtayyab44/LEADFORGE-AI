import re

import dns.resolver
import httpx
from email_validator import EmailNotValidError, validate_email

from .net import safe_get

EMAIL_RE = re.compile(r"[A-Z0-9._%+\\-]+@[A-Z0-9.\\-]+\\.[A-Z]{2,}", re.I)


def extract_email(text: str) -> str | None:
    found = EMAIL_RE.search(text or "")
    return found.group(0).strip(".,;:()[]{}").lower() if found else None


async def check_website_details(url: str) -> tuple[bool, int | None]:
    """Check public-site HTTP reachability without following unsafe redirects."""
    if not url:
        return False, None
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=False, headers={"User-Agent": "LEADFORGE-AI/1.3"}) as client:
            response = await safe_get(client, url)
            return response.status_code < 400, response.status_code
    except (httpx.HTTPError, ValueError):
        return False, None


async def check_website(url: str) -> bool:
    ok, _ = await check_website_details(url)
    return ok


def check_email(email: str | None) -> tuple[bool, bool]:
    """Check syntax and DNS MX only; never claims mailbox existence or deliverability."""
    if not email:
        return False, False
    try:
        result = validate_email(email, check_deliverability=False)
        domain = result.domain
    except EmailNotValidError:
        return False, False
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=4)
        return True, bool(list(answers))
    except Exception:
        return True, False


def email_check_status(email: str | None, syntax_ok: bool, mx_ok: bool) -> str:
    if not email:
        return "no_public_email"
    if not syntax_ok:
        return "invalid_syntax"
    if not mx_ok:
        return "mx_missing"
    return "mx_ok_mailbox_not_checked"


def verification_status(source_has_contact_evidence: bool, website_ok: bool, syntax_ok: bool, mx_ok: bool) -> str:
    return "verified_contact" if all([source_has_contact_evidence, website_ok, syntax_ok, mx_ok]) else "unverified"
