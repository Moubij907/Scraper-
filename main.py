import asyncio

import httpx
from playwright.async_api import async_playwright

import config
from scraper.maps import run_search
from scraper.excel_exporter import export_excel


async def main() -> None:
    all_results: dict = {}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        ctx     = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
            ),
        )

        print(f"\n🚀  Batch runner — {len(config.SEARCHES)} searches — {config.PARALLEL_TABS} parallel tabs\n")

        async with httpx.AsyncClient() as http:
            for idx, query in enumerate(config.SEARCHES, 1):
                print(f"\n[{idx}/{len(config.SEARCHES)}] {query}")
                results = await run_search(query, config.MAX_LEADS_PER_SEARCH, ctx, http)
                all_results[query] = results

                if idx < len(config.SEARCHES):
                    print(f"\n  ⏳  Pausing 8s before next search...")
                    await asyncio.sleep(8)

        await browser.close()

    print(f"\n📊  Exporting to {config.OUTPUT_FILE}...")
    export_excel(all_results, config.OUTPUT_FILE)

    total_leads  = sum(len(v) for v in all_results.values())
    total_emails = sum(1 for v in all_results.values() for r in v if r["Email"])
    total_phones = sum(1 for v in all_results.values() for r in v if r["Phone"])
    pct = round(total_emails / total_leads * 100) if total_leads else 0

    print(f"\n{'='*60}")
    print(f"✅  DONE")
    print(f"   Searches   : {len(config.SEARCHES)}")
    print(f"   Total leads: {total_leads}")
    print(f"   Emails     : {total_emails} ({pct}%)")
    print(f"   Phones     : {total_phones}")
    print(f"   Saved to   : {config.OUTPUT_FILE}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    asyncio.run(main())
