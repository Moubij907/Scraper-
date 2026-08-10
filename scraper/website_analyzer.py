import json
import re
import time
from datetime import date
from urllib.parse import urljoin

from config import (
    WEBSITE_CHECK_TIMEOUT_MS,
    SLOW_SITE_THRESHOLD_SEC,
    ANALYTICS_MARKERS,
    SERVICE_PATHS,
    SOCIAL_DOMAINS,
    ENABLE_RICH_PROFILE,
)

_YEAR_RE = re.compile(r'(?:since|established(?:\s+in)?|founded(?:\s+in)?)\s+(\d{4})', re.IGNORECASE)

_ISSUE_PHRASES = {
    "No SSL":                                   "SSL (https)",
    "Not mobile-friendly":                      "a mobile-friendly redesign",
    "Missing or weak title tag":                "a proper page title",
    "Missing meta description":                 "a meta description",
    "No analytics/tracking found":              "analytics tracking",
    "Outdated copyright year":                  "an updated copyright year",
    "No clear call-to-action / contact form":   "a working contact form",
    "Missing social links":                     "links to their social profiles",
}


def estimate_years_in_business(text: str | None) -> str | None:
    """Best-effort: looks for "since 1998" / "established 2005" style phrases."""
    if not text:
        return None
    m = _YEAR_RE.search(text)
    if not m:
        return None
    year = int(m.group(1))
    current_year = date.today().year
    if 1800 < year <= current_year:
        return str(current_year - year)
    return None


async def fetch_homepage(page, website_url: str) -> tuple[str | None, float]:
    """Load a business's homepage in the given tab and time it. Returns (html, seconds)."""
    start = time.time()
    try:
        resp = await page.goto(website_url, wait_until="domcontentloaded", timeout=WEBSITE_CHECK_TIMEOUT_MS)
        elapsed = time.time() - start
        if not resp or not resp.ok:
            return None, elapsed
        return await page.content(), elapsed
    except Exception:
        return None, time.time() - start


def check_website_issues(website_url: str, html: str | None, load_time: float) -> str:
    if html is None:
        return "Could not check"

    issues: list[str] = []

    if not website_url.lower().startswith("https://"):
        issues.append("No SSL")
    if not re.search(r'<meta[^>]+name=["\']viewport["\']', html, re.IGNORECASE):
        issues.append("Not mobile-friendly")

    title_m = re.search(r'<title[^>]*>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
    if not title_m or len(title_m.group(1).strip()) < 10:
        issues.append("Missing or weak title tag")

    desc_m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', html, re.IGNORECASE)
    if not desc_m or len(desc_m.group(1).strip()) < 10:
        issues.append("Missing meta description")

    if not any(marker in html for marker in ANALYTICS_MARKERS):
        issues.append("No analytics/tracking found")

    if load_time > SLOW_SITE_THRESHOLD_SEC:
        issues.append(f"Slow load ({load_time:.1f}s)")

    year_matches = re.findall(r'(?:©|&copy;)\s*(\d{4})', html, re.IGNORECASE)
    if year_matches and int(max(year_matches)) < date.today().year - 2:
        issues.append("Outdated copyright year")

    has_cta = re.search(r'<form', html, re.IGNORECASE) or re.search(
        r'contact us|get a quote|book now|request a quote|call now', html, re.IGNORECASE
    )
    if not has_cta:
        issues.append("No clear call-to-action / contact form")

    if not extract_social_links(html):
        issues.append("Missing social links")

    return ", ".join(issues) if issues else "Looks solid"


def build_update_summary(website_issues: str) -> str:
    """Turns the comma-separated Website Issues string into a short plain-English sentence."""
    if website_issues in ("Looks solid", "Could not check", "N/A", ""):
        return ""

    phrases = []
    for token in website_issues.split(", "):
        if token.startswith("Slow load"):
            phrases.append("a faster-loading site")
        else:
            phrases.append(_ISSUE_PHRASES.get(token, token.lower()))

    if len(phrases) == 1:
        joined = phrases[0]
    elif len(phrases) == 2:
        joined = f"{phrases[0]} and {phrases[1]}"
    else:
        joined = ", ".join(phrases[:-1]) + f", and {phrases[-1]}"

    return f"Site needs {joined}."


def extract_social_links(html: str) -> dict:
    social: dict = {}
    for name, domains in SOCIAL_DOMAINS.items():
        for m in re.finditer(r'href=["\'](https?://[^"\']+)["\']', html, re.IGNORECASE):
            link = m.group(1)
            if any(d in link.lower() for d in domains):
                social[name] = link
                break
    return social


def extract_existing_content(html: str) -> dict:
    """Best-effort content inventory for redesign pitches — reuses the homepage HTML
    already fetched for the Website Issues check, no extra page loads."""
    content: dict = {}

    headlines: list[str] = []
    for m in re.finditer(r'<h[123][^>]*>(.*?)</h[123]>', html, re.IGNORECASE | re.DOTALL):
        text = re.sub(r'<[^>]+>', '', m.group(1)).strip()
        if text and text not in headlines:
            headlines.append(text)
    if headlines:
        content["headlines"] = headlines[:15]

    paragraphs = []
    for m in re.finditer(r'<p[^>]*>(.*?)</p>', html, re.IGNORECASE | re.DOTALL):
        text = re.sub(r'<[^>]+>', '', m.group(1)).strip()
        if text:
            paragraphs.append(text)
    body_text = " ".join(paragraphs).strip()
    if body_text:
        content["body_text"] = body_text[:800]

    return content


def extract_logo_url(html: str, base_url: str) -> str | None:
    og_m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\'](.*?)["\']', html, re.IGNORECASE)
    return urljoin(base_url, og_m.group(1)) if og_m else None


async def extract_services(page, website_url: str) -> str | None:
    """Best-effort: look for a Services/Products page and pull its heading + list items verbatim."""
    base = website_url.rstrip("/")
    for path in SERVICE_PATHS:
        try:
            resp = await page.goto(urljoin(base + "/", path.lstrip("/")), wait_until="domcontentloaded", timeout=8000)
            if not resp or not resp.ok:
                continue
            heading = await page.query_selector("h1, h2")
            items = await page.query_selector_all("li")
            heading_text = (await heading.inner_text()).strip() if heading else ""
            item_texts = [t for t in [(await i.inner_text()).strip() for i in items[:15]] if t]
            if heading_text or item_texts:
                return "\n".join([heading_text] + item_texts).strip()
        except Exception:
            continue
    return None


async def build_company_profile(page, website_url: str | None, homepage_html: str | None, place: dict) -> str:
    """Combine Maps data + website data into a JSON profile. Missing pieces are silently omitted."""
    profile: dict = {}

    for key in ("category", "address", "phone"):
        if place.get(key):
            profile[key] = place[key]
    if place.get("hours"):
        profile["opening_hours"] = place["hours"]

    # "about" comes from Maps and is the only description source for leads with no website.
    if place.get("about"):
        profile["description"] = place["about"]
    elif homepage_html:
        desc_m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', homepage_html, re.IGNORECASE)
        if desc_m and len(desc_m.group(1).strip()) >= 10:
            profile["description"] = desc_m.group(1).strip()

    if place.get("review_snippets"):
        profile["review_snippets"] = place["review_snippets"]
    if place.get("photo_count"):
        profile["photo_count"] = place["photo_count"]

    years = place.get("years_in_business") or (estimate_years_in_business(homepage_html) if homepage_html else None)
    if years:
        profile["years_in_business_est"] = years

    if homepage_html:
        social = extract_social_links(homepage_html)
        if social:
            profile["social"] = social
        logo = extract_logo_url(homepage_html, website_url)
        if logo:
            profile["logo_url"] = logo

        if ENABLE_RICH_PROFILE:
            existing_content = extract_existing_content(homepage_html)
            if existing_content:
                profile["existing_content"] = existing_content

    if website_url:
        try:
            services = await extract_services(page, website_url)
            if services:
                profile["services"] = services
        except Exception:
            pass

    return json.dumps(profile, ensure_ascii=False)
