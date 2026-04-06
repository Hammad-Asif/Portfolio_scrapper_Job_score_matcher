"""
Playwright + OpenRouter (free model) scraper for JS-heavy portfolio sites.

Strategy:
  1. Playwright navigates, clicks ALL tabs/accordions, scrolls fully
  2. Full visible text is extracted (clean, no HTML noise)
  3. LLM via centralized llm_service parses the text into structured JSON

Install:
    pip install playwright requests
    playwright install chromium

Get a free OpenRouter API key at: https://openrouter.ai/keys
Free models list:          https://openrouter.ai/models?q=free
"""

import sys
import json
import asyncio
import re
import os
from datetime import datetime

from playwright.async_api import async_playwright

# Add parent directory to path so we can import llm_service
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.llm_service import llm_service


# ── Config ─────────────────────────────────────────────────────────────────────
# Default model for portfolio parsing (fast model for extraction)
LLM_MODEL = os.environ.get("OPENROUTER_AI_MODEL", "qwen/qwen3.6-plus:free")

MAX_TEXT_CHARS = 30000   # free models have smaller context windows
MAX_SCROLLS    = 15
# ───────────────────────────────────────────────────────────────────────────────


async def _interact_and_extract(url: str) -> dict:
    """
    Step 1 — Browser work:
      - Navigate and wait for JS hydration
      - Click every tab / accordion / 'show more' button
      - Scroll to load lazy content
      - Return: { text, links, images, source_url, error }
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
                "--window-size=1920,1080",
            ]
        )
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            java_script_enabled=True,
            locale="en-US",
        )
        await context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
            "window.chrome = { runtime: {} };"
        )
        page = await context.new_page()

        raw_data = {"text": "", "links": [], "images": [], "source_url": url, "error": None}

        try:
            # ── Navigate ──────────────────────────────────────────────────────
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)

            for sel in ["#root", "#__next", "#app", ".App", "main", "body"]:
                try:
                    await page.wait_for_selector(sel, timeout=4000)
                    break
                except Exception:
                    continue

            try:
                await page.wait_for_load_state("networkidle", timeout=12000)
            except Exception:
                pass

            await page.wait_for_timeout(2500)

            # ── Click all tabs ────────────────────────────────────────────────
            clicked_tabs = set()
            for sel in ['[role="tab"]', '[data-tab]', '[data-target]',
                        '.tab-item', '.nav-tab', '.tab', 'button.tab', 'li.tab']:
                try:
                    for tab in await page.query_selector_all(sel):
                        key = (await tab.inner_text()).strip().lower()
                        if key and key not in clicked_tabs:
                            try:
                                await tab.click(timeout=2000)
                                clicked_tabs.add(key)
                                await page.wait_for_timeout(600)
                            except Exception:
                                pass
                except Exception:
                    pass

            # ── Expand accordions ─────────────────────────────────────────────
            for sel in ['[aria-expanded="false"]', 'details:not([open]) summary',
                        'button[aria-controls]', '[data-toggle="collapse"]']:
                try:
                    for item in await page.query_selector_all(sel):
                        try:
                            await item.click(timeout=1500)
                            await page.wait_for_timeout(400)
                        except Exception:
                            pass
                except Exception:
                    pass

            # ── Click "show more / load more" ─────────────────────────────────
            show_more_re = re.compile(
                r'show\s*more|load\s*more|view\s*all|see\s*all|read\s*more', re.IGNORECASE
            )
            try:
                for btn in await page.query_selector_all('button, a[role="button"]'):
                    if show_more_re.search((await btn.inner_text()).strip()):
                        try:
                            await btn.click(timeout=1500)
                            await page.wait_for_timeout(700)
                        except Exception:
                            pass
            except Exception:
                pass

            # ── Scroll to load lazy content ────────────────────────────────────
            prev_height = 0
            for _ in range(MAX_SCROLLS):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(800)
                new_height = await page.evaluate("document.body.scrollHeight")
                if new_height == prev_height:
                    break
                prev_height = new_height

            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(500)

            # ── Extract clean visible text ────────────────────────────────────
            visible_text = await page.evaluate("""() => {
                ['script','style','noscript','template','nav','footer','header',
                 'aside','[role=banner]','[role=navigation]',
                 '.cookie','#cookie','[class*=cookie]','[class*=banner]']
                .forEach(sel => document.querySelectorAll(sel).forEach(el => el.remove()));
                return document.body.innerText;
            }""")

            lines  = [l.strip() for l in visible_text.splitlines() if l.strip()]
            deduped, prev = [], None
            for line in lines:
                if line != prev:
                    deduped.append(line)
                prev = line
            raw_data["text"] = "\n".join(deduped)[:MAX_TEXT_CHARS]

            # ── Extract links & images ────────────────────────────────────────
            raw_data["links"] = await page.evaluate("""() =>
                [...document.querySelectorAll('a[href]')]
                    .map(a => ({ text: a.innerText.trim(), href: a.href }))
                    .filter(l => l.href && !l.href.startsWith('javascript'))
                    .slice(0, 200)
            """)
            raw_data["images"] = await page.evaluate("""() =>
                [...document.querySelectorAll('img[src]')]
                    .map(img => ({ alt: img.alt, src: img.src }))
                    .slice(0, 100)
            """)

        except Exception as e:
            raw_data["error"] = str(e)
        finally:
            await context.close()
            await browser.close()

    return raw_data


def _llm_parse(raw_data: dict, model: str = None) -> dict:
    """
    Step 2 — LLM work via centralized llm_service:
      Sends full page text + links → receives structured JSON back.
      Uses rate-limited retry logic from llm_service.
    """
    link_summary = "\n".join(
        f"  {l['text'][:60]} -> {l['href'][:120]}"
        for l in raw_data["links"]
        if l.get("text") and l.get("href")
    )[:2000]

    prompt = f"""You are a data extraction assistant. Below is the complete visible text of a portfolio website, followed by its links.

Extract all available information and return ONLY a valid JSON object with exactly these keys (no markdown, no explanation):

{{
  "name": "full name of the person",
  "title": "job title or professional role",
  "about": "biography or about section text",
  "skills": ["skill1", "skill2"],
  "projects": [
    {{
      "title": "",
      "description": "",
      "tech": ["tech1"],
      "link": "",
      "image": ""
    }}
  ],
  "experience": [
    {{
      "title": "job title",
      "company": "",
      "duration": "e.g. 2020 - 2023",
      "location": "",
      "description": ""
    }}
  ],
  "education": [
    {{
      "degree": "",
      "institution": "",
      "year": "",
      "description": ""
    }}
  ],
  "social_links": {{
    "github": "",
    "linkedin": "",
    "twitter": "",
    "other": []
  }},
  "contact": {{
    "email": "",
    "phone": ""
  }}
}}

Rules:
- Return ONLY the raw JSON object. No ```json fences, no extra text.
- Use "" for missing strings, [] for missing arrays.
- Extract ALL projects, experience, and education entries you find.
- Content may be spread across tabs — consolidate everything.
- Use the links list to find GitHub, LinkedIn, Twitter URLs.
- Deduplicate entries that appear more than once.

--- WEBSITE TEXT ---
{raw_data['text']}

--- LINKS ON PAGE ---
{link_summary}
"""

    # Use centralized LLM service with rate limiting retry
    model_to_use = model or LLM_MODEL
    reply = llm_service._call_llm(prompt, model=model_to_use)
    
    if reply is None:
        return {"llm_error": "No response from LLM"}
    
    return llm_service._parse_json_response(reply)


async def scrape_async(url: str, model: str = None) -> dict:
    """Full pipeline: browser interaction → visible text → LLM → structured JSON."""
    raw    = await _interact_and_extract(url)
    result = {"scraped_at": datetime.now().isoformat(), "source_url": url}

    if raw.get("error"):
        result["error"] = raw["error"]
        return result

    if not raw.get("text"):
        result["error"] = "No text extracted from page"
        return result

    parsed = _llm_parse(raw, model=model)
    result.update(parsed)

    # Backfill missing project images from page image list
    page_images = [img["src"] for img in raw.get("images", []) if img.get("src")]
    for project in result.get("projects", []):
        if not project.get("image") and page_images:
            project["image"] = page_images.pop(0)

    return result


def scrape(url: str, model: str = None) -> dict:
    """Sync wrapper — safe to call from plain scripts and from inside FastAPI."""
    try:
        asyncio.get_running_loop()
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            return pool.submit(asyncio.run, scrape_async(url, model=model)).result()
    except RuntimeError:
        return asyncio.run(scrape_async(url, model=model))


# ── FastAPI usage ──────────────────────────────────────────────────────────────
#
#   from fastapi import FastAPI
#   app = FastAPI()
#
#   @app.get("/scrape")
#   async def scrape_endpoint(url: str):
#       return await scrape_async(url)   # always use scrape_async inside FastAPI
#
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scraper_worker.py <url>")
        sys.exit(1)
    result = scrape(sys.argv[1])
    print(json.dumps(result, indent=2, ensure_ascii=False))