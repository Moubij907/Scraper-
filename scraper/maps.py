import asyncio
import re

import httpx

from config import (
    PARALLEL_TABS,
    ENABLE_COMPANY_PROFILE,
    ENABLE_RICH_PROFILE,
    ENABLE_UPDATE_SUMMARY,
    ENABLE_SOCIAL_EMAIL_RECOVERY,
    ENABLE_AI_PITCH,
    REVIEW_SNIPPET_COUNT,
    REVIEW_SNIPPET_MAX_CHARS,
)
from scraper.email_finder import find_best_email
from scraper.website_analyzer import (
    fetch_homepage,
    check_website_issues,
    build_company_profile,
    build_update_summary,
    estimate_years_in_business,
)
from scraper.lead_scoring import determine_pitch_type, compute_lead_score
from scraper.social_lookup import find_email_via_social
from scraper.ai_pitch import generate_ai_pitch


async def scroll_results(page, max_leads: int) -> list:
    """Scroll the Google Maps results panel until max_leads are loaded or no new results appear."""
    print("  Scrolling results panel...")
    prev  = 0
    stall = 0
    while True:
        cards = await page.query_selector_all('a[href*="/maps/place/"]')
        seen: dict = {}
        for c in cards:
            h = await c.get_attribute("href")
            if h and h not in seen:
                seen[h] = c
        count = len(seen)
        print(f"  {count} listings loaded...")
        if count >= max_leads:
            break
        if count == prev:
            stall += 1
            if stall >= 5:
                break
        else:
            stall = 0
        prev = count
        panel = await page.query_selector('div[role="feed"]')
        if panel:
            await panel.evaluate("el => el.scrollBy(0, 900)")
        await page.wait_for_timeout(1300)
    return list(seen.values())[:max_leads]


async def extract_place(page, url: str) -> dict:
    """Open a Maps place URL and extract website, phone, address, and (best-effort) rating/reviews/category/hours/about."""
    out: dict = {
        "website": None, "phone": None, "address": None,
        "rating": None, "review_count": None, "category": None,
        "hours": None, "about": None, "review_snippets": [],
        "photo_count": None, "years_in_business": None,
    }
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(2000)
        content = await page.content()

        phone_m = re.search(r'tel:([\+\d\s\(\)\-]{7,20})', content)
        if phone_m:
            out["phone"] = phone_m.group(1).strip()

        w_el = await page.query_selector('a[data-item-id="authority"]')
        if w_el:
            out["website"] = await w_el.get_attribute("href")

        a_el = await page.query_selector('[data-item-id="address"]')
        if a_el:
            out["address"] = (await a_el.inner_text()).strip()

        # Best-effort — unlike phone/website/address, Maps doesn't expose stable
        # data-item-id hooks for these, so expect gaps.
        rating_m = re.search(r'aria-label="(\d+(?:\.\d+)?)\s*stars"', content, re.IGNORECASE)
        if rating_m:
            out["rating"] = rating_m.group(1)

        review_m = re.search(r'aria-label="([\d,]+)\s*[Rr]eview', content)
        if review_m:
            out["review_count"] = review_m.group(1).replace(",", "")

        cat_el = await page.query_selector('button[jsaction*="category"]')
        if cat_el:
            out["category"] = (await cat_el.inner_text()).strip()

        hours_el = await page.query_selector('[data-item-id="oh"]')
        if hours_el:
            out["hours"] = (await hours_el.inner_text()).strip()

        about_el = await page.query_selector('[data-attrid="description"], div.PYvSYb')
        if about_el:
            out["about"] = (await about_el.inner_text()).strip()

        # Rich-profile extras — the flakiest of the bunch: Maps' class names for photo
        # counts and inline review snippets are obfuscated and change without notice.
        if ENABLE_RICH_PROFILE and ENABLE_COMPANY_PROFILE:
            photo_m = re.search(r'([\d,]+)\s*photos?\b', content, re.IGNORECASE)
            if photo_m:
                out["photo_count"] = photo_m.group(1).replace(",", "")

            if out["about"]:
                out["years_in_business"] = estimate_years_in_business(out["about"])

            try:
                snippet_els = await page.query_selector_all('.wiI7pd')
                snippets = []
                for el in snippet_els[:REVIEW_SNIPPET_COUNT]:
                    text = (await el.inner_text()).strip()
                    if text:
                        snippets.append(text[:REVIEW_SNIPPET_MAX_CHARS])
                out["review_snippets"] = snippets
            except Exception:
                pass
    except Exception as e:
        print(f"    ⚠️  {e}")
    return out


async def process_one(
    i: int,
    total: int,
    href: str,
    label: str,
    ctx,
    http: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    counter: list,
) -> dict:
    """Process a single business listing — runs concurrently with others via semaphore."""
    async with semaphore:
        name = label.strip()
        tab  = await ctx.new_page()
        try:
            place = await extract_place(tab, href)
            email, source = await find_best_email(place["website"], tab, http)
        except Exception:
            place = {"phone": None, "website": None, "address": None,
                     "rating": None, "review_count": None, "category": None,
                     "hours": None, "about": None, "review_snippets": [],
                     "photo_count": None, "years_in_business": None}
            email, source = None, ""

        has_website = bool(place["website"])
        homepage_html, website_issues = None, "N/A"
        if has_website:
            try:
                homepage_html, load_time = await fetch_homepage(tab, place["website"])
                website_issues = check_website_issues(place["website"], homepage_html, load_time)
            except Exception:
                website_issues = "Could not check"

        update_summary = ""
        if has_website and ENABLE_UPDATE_SUMMARY:
            update_summary = build_update_summary(website_issues)

        if not has_website and not email and ENABLE_SOCIAL_EMAIL_RECOVERY:
            try:
                email, source = await find_email_via_social(name, place["address"] or "", tab)
            except Exception:
                email, source = None, ""

        contact_method = "Email" if email else ("Call/SMS" if place["phone"] else "")

        company_profile = "{}"
        if ENABLE_COMPANY_PROFILE:
            try:
                company_profile = await build_company_profile(tab, place["website"], homepage_html, place)
            except Exception:
                company_profile = "{}"

        await tab.close()

        pitch_type = determine_pitch_type(has_website)
        lead_score = compute_lead_score(has_website, website_issues, place.get("rating"), place.get("review_count"))

        ai_pitch = ""
        if ENABLE_AI_PITCH:
            try:
                ai_pitch = await generate_ai_pitch(company_profile, pitch_type)
            except Exception:
                ai_pitch = ""

        counter[0] += 1
        status = f"✅ {email}" if email else "— no email"
        print(f"  [{counter[0]}/{total}] {name[:45]:<45} {status}")

        return {
            "No":              i + 1,
            "Name":            name,
            "Phone":           place["phone"] or "",
            "Email":           email or "",
            "Email Source":    source,
            "Website":         place["website"] or "",
            "Address":         place["address"] or "",
            "Maps URL":        href,
            "Has Website":     "Yes" if has_website else "No",
            "Pitch Type":      pitch_type,
            "Website Issues":  website_issues,
            "Rating":          place.get("rating") or "",
            "Review Count":    place.get("review_count") or "",
            "Lead Score":      lead_score,
            "Company Profile": company_profile,
            "Contact Method":  contact_method,
            "Update Summary":  update_summary,
            "AI Pitch":        ai_pitch,
        }


async def run_search(query: str, max_leads: int, ctx, http: httpx.AsyncClient) -> list[dict]:
    """Run one search query: scroll Maps, collect listings, process all in parallel."""
    maps_page = await ctx.new_page()

    print(f"\n{'='*60}")
    print(f"🔍  {query}")
    print(f"{'='*60}")

    encoded = query.replace(" ", "+")
    # domcontentloaded avoids networkidle hanging on Google Maps' continuous background requests
    await maps_page.goto(
        f"https://www.google.com/maps/search/{encoded}",
        wait_until="domcontentloaded",
        timeout=60000,
    )
    await maps_page.wait_for_timeout(2000)

    try:
        btn = await maps_page.query_selector('form:nth-child(2) button')
        if btn:
            await btn.click()
            await maps_page.wait_for_timeout(1000)
    except Exception:
        pass

    cards = await scroll_results(maps_page, max_leads)

    # Extract href/label while the page is still open to avoid TargetClosedError
    items: list[tuple[str, str]] = []
    for card in cards:
        href  = await card.get_attribute("href")
        label = await card.get_attribute("aria-label") or "Unknown"
        if href:
            items.append((href, label))

    await maps_page.close()
    print(f"\n✅  {len(items)} listings — processing {PARALLEL_TABS} at a time...\n")

    semaphore = asyncio.Semaphore(PARALLEL_TABS)
    counter   = [0]
    tasks = [
        process_one(i, len(items), href, label, ctx, http, semaphore, counter)
        for i, (href, label) in enumerate(items)
    ]
    results = [r for r in await asyncio.gather(*tasks) if r]

    for i, r in enumerate(results):
        r["No"] = i + 1

    found = sum(1 for r in results if r["Email"])
    print(f"\n  ✉️  {found}/{len(results)} emails found for: {query}")
    return results
