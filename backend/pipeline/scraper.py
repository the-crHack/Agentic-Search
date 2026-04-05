"""
Stage 2: Scraper
Fetches each URL concurrently. Timeout is configurable per request.
Falls back to Tavily snippet if a page is slow or blocks us.
"""
import asyncio
import httpx
from bs4 import BeautifulSoup
from models import SearchResult

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}
MAX_CHARS = 6000  # more context = better entity descriptions
SCRAPE_CACHE: dict[str, dict] = {}


async def _fetch_one(client: httpx.AsyncClient, result: SearchResult, timeout: int) -> dict:
    if result.url in SCRAPE_CACHE:
        return dict(SCRAPE_CACHE[result.url])

    try:
        resp = await client.get(result.url, headers=HEADERS, timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = " ".join(soup.get_text(separator=" ", strip=True).split())
        payload = {
            "url": result.url,
            "title": result.title,
            "snippet": result.snippet,
            "text": text[:MAX_CHARS] or result.snippet,
        }
        SCRAPE_CACHE[result.url] = payload
        return dict(payload)
    except Exception:
        # fall back to Tavily snippet — still useful for extraction
        payload = {
            "url": result.url,
            "title": result.title,
            "snippet": result.snippet,
            "text": result.snippet,
        }
        SCRAPE_CACHE[result.url] = payload
        return dict(payload)


async def scrape_all(results: list[SearchResult], timeout: int = 6) -> list[dict]:
    async with httpx.AsyncClient() as client:
        tasks = [_fetch_one(client, r, timeout) for r in results]
        pages = await asyncio.gather(*tasks)
        return [page for page in pages if page.get("text")]
