import re
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
import httpx
from bs4 import BeautifulSoup

EMAIL_RE = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)
PHONE_RE = re.compile(r"(?:\+\d{1,3}[\s.-]?)?(?:\(?\d{2,5}\)?[\s.-]?)?\d{3,4}[\s.-]?\d{3,5}")
ROLE_PREFIXES = ("info@", "sales@", "hello@", "contact@", "support@", "office@", "marketing@", "business@", "admin@")

async def discover_public_contacts(website: str) -> dict:
    parsed = urlparse(website)
    host = parsed.netloc.lower().removeprefix("www.")
    result = {"email": None, "phone": None, "evidence": "", "pages_checked": []}
    if not host:
        return result
    headers = {"User-Agent": "LEADFORGE-AI/1.0 (+public business contact discovery)"}
    async with httpx.AsyncClient(timeout=9, follow_redirects=True, headers=headers) as client:
        allowed = True
        try:
            robots = await client.get(urljoin(website, "/robots.txt"))
            if robots.status_code < 400:
                parser = RobotFileParser()
                parser.set_url(urljoin(website, "/robots.txt"))
                parser.parse(robots.text.splitlines())
                allowed = parser.can_fetch(headers["User-Agent"], website)
        except httpx.HTTPError:
            pass
        if not allowed:
            return result
        urls = [website]
        try:
            home = await client.get(website)
            if home.status_code < 400:
                soup = BeautifulSoup(home.text[:1_000_000], "html.parser")
                for a in soup.select("a[href]"):
                    href = urljoin(website, a.get("href", ""))
                    p = urlparse(href)
                    label = (a.get_text(" ", strip=True) + " " + href).lower()
                    if p.netloc.lower().removeprefix("www.") == host and any(k in label for k in ("contact", "about", "get in touch")):
                        if href not in urls and len(urls) < 4:
                            urls.append(href)
        except httpx.HTTPError:
            pass
        email_candidates, phone_candidates, evidence = [], [], []
        for url in urls:
            try:
                response = await client.get(url)
                if response.status_code >= 400 or "text/html" not in response.headers.get("content-type", ""):
                    continue
                text = BeautifulSoup(response.text[:1_000_000], "html.parser").get_text(" ", strip=True)
                result["pages_checked"].append(url)
                evidence.append(url + " :: " + text[:1600])
                for match in EMAIL_RE.findall(text):
                    candidate = match.lower()
                    if candidate.split("@")[-1].removeprefix("www.") == host and candidate.startswith(ROLE_PREFIXES):
                        email_candidates.append(candidate)
                phone_candidates.extend(PHONE_RE.findall(text))
            except httpx.HTTPError:
                continue
        result["email"] = email_candidates[0] if email_candidates else None
        result["phone"] = phone_candidates[0].strip() if phone_candidates else None
        result["evidence"] = "\n".join(evidence)[:5000]
    return result
