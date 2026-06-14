import re
from urllib.parse import urlparse, urljoin

import httpx

from config import (
    JUNK_PATTERNS,
    CONTACT_PATHS,
    OBFUSCATED_EMAIL_RE,
    HUNTER_API_KEY,
    SNOV_CLIENT_ID,
    SNOV_CLIENT_SECRET,
)


def clean_email(email: str) -> str | None:
    email = email.lower().strip().rstrip('.,;:')
    if any(j in email for j in JUNK_PATTERNS):
        return None
    if not re.match(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$', email):
        return None
    return email


def extract_emails_from_text(text: str) -> list[str]:
    found = re.findall(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}', text)
    found += re.findall(r'mailto:([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})', text)
    for m in OBFUSCATED_EMAIL_RE.finditer(text):
        found.append(f"{m.group(1)}@{m.group(2)}.{m.group(3)}")
    return list(dict.fromkeys(e for e in (clean_email(x) for x in found) if e))


def get_domain(url: str) -> str:
    parsed = urlparse(url)
    return (parsed.netloc or url).replace("www.", "").strip("/")


async def scrape_site_for_emails(page, website_url: str) -> list[str]:
    all_emails: list[str] = []
    base = website_url.rstrip("/")

    sitemap_urls: list[str] = []
    try:
        await page.goto(f"{base}/sitemap.xml", wait_until="domcontentloaded", timeout=8000)
        links = re.findall(r'<loc>(.*?)</loc>', await page.content())
        sitemap_urls = [
            link for link in links
            if any(k in link.lower() for k in ['contact', 'about', 'team', 'staff', 'reach'])
        ][:3]
    except Exception:
        pass

    pages_to_check = [urljoin(base + "/", p.lstrip("/")) for p in CONTACT_PATHS]
    pages_to_check.extend(sitemap_urls)

    for url in pages_to_check:
        try:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=10000)
            if not resp or not resp.ok:
                continue
            all_emails.extend(extract_emails_from_text(await page.content()))
            if len(all_emails) >= 3:
                break
        except Exception:
            continue

    return list(dict.fromkeys(all_emails))


_snov_token_cache: dict = {"token": None}


async def _get_snov_token(client: httpx.AsyncClient) -> str | None:
    if _snov_token_cache["token"]:
        return _snov_token_cache["token"]
    if not SNOV_CLIENT_ID or not SNOV_CLIENT_SECRET:
        return None
    try:
        r = await client.post(
            "https://api.snov.io/v1/oauth/access_token",
            json={
                "grant_type":    "client_credentials",
                "client_id":     SNOV_CLIENT_ID,
                "client_secret": SNOV_CLIENT_SECRET,
            },
            timeout=8,
        )
        token = r.json().get("access_token")
        _snov_token_cache["token"] = token
        return token
    except Exception:
        return None


async def hunter_lookup(domain: str, client: httpx.AsyncClient) -> str | None:
    if not HUNTER_API_KEY:
        return None
    try:
        r = await client.get(
            "https://api.hunter.io/v2/domain-search",
            params={"domain": domain, "api_key": HUNTER_API_KEY, "limit": 3},
            timeout=8,
        )
        emails = r.json().get("data", {}).get("emails", [])
        if emails:
            return emails[0].get("value")
    except Exception:
        pass
    return None


async def snov_lookup(domain: str, client: httpx.AsyncClient) -> str | None:
    token = await _get_snov_token(client)
    if not token:
        return None
    try:
        r = await client.post(
            "https://api.snov.io/v2/domain-emails-with-info",
            json={"access_token": token, "domain": domain, "type": "all", "limit": 3},
            timeout=8,
        )
        emails = r.json().get("emails", [])
        if emails:
            return emails[0].get("email")
    except Exception:
        pass
    return None


async def find_best_email(
    website_url: str | None,
    page,
    http_client: httpx.AsyncClient,
) -> tuple[str | None, str]:
    """Try email sources in priority order: Hunter.io → Snov.io → website scan."""
    if not website_url:
        return None, ""

    domain = get_domain(website_url)

    email = await hunter_lookup(domain, http_client)
    if email:
        return email, "Hunter.io"

    email = await snov_lookup(domain, http_client)
    if email:
        return email, "Snov.io"

    emails = await scrape_site_for_emails(page, website_url)
    if emails:
        return emails[0], "Website scan"

    return None, ""
