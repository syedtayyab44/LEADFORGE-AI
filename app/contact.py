import re
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from .net import safe_get

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+[.][A-Z]{2,}", re.I)
PHONE_RE = re.compile(r"(?:[+][0-9]{1,3}[ .-]?)?(?:[(]?[0-9]{2,5}[)]?[ .-]?)?[0-9]{3,4}[ .-]?[0-9]{3,5}")
ROLE_PREFIXES = ("info@", "sales@", "hello@", "contact@", "support@", "office@", "marketing@", "business@", "admin@")


async def discover_public_contacts(website: str) -> dict:
    parsed = urlparse(website)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    result = {"email": None, "phone": None, "linkedin_url": None, "evidence": "", "pages_checked": []}
    if not host:
        return result
    headers = {"User-Agent": "LEADFORGE-AI/1.3 (+public business contact discovery)"}
    async with httpx.AsyncClient(timeout=9, follow_redirects=False, headers=headers) as client:
        # Fail closed when robots.txt cannot be retrieved or returns a server error.
        # A genuine 404 means no robots policy is published for this origin.
        robots_url = urljoin(website, "/robots.txt")
        try:
            robots = await safe_get(client, robots_url)
        except (httpx.HTTPError, ValueError):
            return result
        robots_host = (urlparse(str(robots.url)).hostname or "").lower().removeprefix("www.")
        if robots_host != host:
            return result
        if robots.status_code == 404:
            parser = RobotFileParser()
            parser.parse([])
        elif robots.status_code >= 400:
            return result
        else:
            parser = RobotFileParser()
            parser.set_url(robots_url)
            parser.parse(robots.text.splitlines())

        if not parser.can_fetch(headers["User-Agent"], website):
            return result
        urls = [website]
        email_candidates, phone_candidates, evidence = [], [], []
        try:
            home = await safe_get(client, website)
            home_host = (urlparse(str(home.url)).hostname or "").lower().removeprefix("www.")
            if home_host != host:
                return result
            if home.status_code < 400:
                soup = BeautifulSoup(home.text[:1_000_000], "html.parser")
                for anchor in soup.select("a[href]"):
                    href = urljoin(website, anchor.get("href", ""))
                    link = urlparse(href)
                    label = (anchor.get_text(" ", strip=True) + " " + href).lower()
                    if (link.hostname or "").lower().removeprefix("www.") == host:
                        if any(word in label for word in ("contact", "about", "get in touch")):
                            if href not in urls and len(urls) < 4:
                                urls.append(href)
                    elif (link.hostname or "").lower() == "linkedin.com" or (link.hostname or "").lower().endswith(".linkedin.com"):
                        path = link.path.lower()
                        if result["linkedin_url"] is None and (path.startswith("/company/") or path.startswith("/showcase/")):
                            result["linkedin_url"] = href.split("?", 1)[0]
        except (httpx.HTTPError, ValueError):
            pass
        for url in urls:
            # Apply robots policy independently to every same-domain page.
            if not parser.can_fetch(headers["User-Agent"], url):
                continue
            try:
                response = await safe_get(client, url)
                response_host = (urlparse(str(response.url)).hostname or "").lower().removeprefix("www.")
                if response_host != host:
                    continue
                if response.status_code >= 400 or "text/html" not in response.headers.get("content-type", ""):
                    continue
                text = BeautifulSoup(response.text[:1_000_000], "html.parser").get_text(" ", strip=True)
                result["pages_checked"].append(str(response.url))
                evidence.append(str(response.url) + " :: " + text[:1600])
                for match in EMAIL_RE.findall(text):
                    candidate = match.lower()
                    if candidate.split("@")[-1].removeprefix("www.") == host and candidate.startswith(ROLE_PREFIXES):
                        email_candidates.append(candidate)
                phone_candidates.extend(PHONE_RE.findall(text))
            except (httpx.HTTPError, ValueError):
                continue
        result["email"] = email_candidates[0] if email_candidates else None
        result["phone"] = phone_candidates[0].strip() if phone_candidates else None
        result["evidence"] = "\n".join(evidence)[:5000]
    return result
