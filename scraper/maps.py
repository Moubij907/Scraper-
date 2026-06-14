import asyncio
import re

import httpx

from config import PARALLEL_TABS
from scraper.email_finder import find_best_email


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
    """Open a Maps place URL and extract website, phone, and address."""
    out: dict = {"website": None, "phone": None, "address": None}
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
            place = {"phone": None, "website": None, "address": None}
            email, source = None, ""
        finally:
            await tab.close()

        counter[0] += 1
        status = f"✅ {email}" if email else "— no email"
        print(f"  [{counter[0]}/{total}] {name[:45]:<45} {status}")

        return {
            "No":           i + 1,
            "Name":         name,
            "Phone":        place["phone"] or "",
            "Email":        email or "",
            "Email Source": source,
            "Website":      place["website"] or "",
            "Address":      place["address"] or "",
            "Maps URL":     href,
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
