import re
import httpx
import dns.resolver
from email_validator import validate_email, EmailNotValidError

EMAIL_RE = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)

def extract_email(text: str) -> str | None:
    found = EMAIL_RE.search(text or "")
    return found.group(0).strip(".,;:()[]{}") if found else None

async def check_website(url: str) -> bool:
    if not url:
        return False
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=True, headers={"User-Agent":"LEADFORGE-AI/1.0"}) as client:
            r = await client.get(url)
            return r.status_code < 400
    except httpx.HTTPError:
        return False

def check_email(email: str | None) -> tuple[bool, bool]:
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

def verification_status(source_has_contact_evidence: bool, website_ok: bool, syntax_ok: bool, mx_ok: bool) -> str:
    return "verified_contact" if all([source_has_contact_evidence, website_ok, syntax_ok, mx_ok]) else "unverified"
