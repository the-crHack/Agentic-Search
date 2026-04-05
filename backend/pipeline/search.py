"""
Stage 1: Search
Uses Tavily API to get top web results for a query.
"""
import os
from functools import lru_cache
from urllib.parse import urlparse
from tavily import TavilyClient
from tavily.errors import InvalidAPIKeyError, UsageLimitExceededError
from models import SearchResult


class SearchError(Exception):
    """Raised when search fails — caught in main.py and converted to HTTPException."""
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _domain(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


def _diversify_results(results: tuple[SearchResult, ...], num_results: int) -> tuple[SearchResult, ...]:
    by_domain: dict[str, list[SearchResult]] = {}
    domain_order: list[str] = []

    for result in results:
        domain = _domain(result.url) or result.url
        if domain not in by_domain:
            by_domain[domain] = []
            domain_order.append(domain)
        by_domain[domain].append(result)

    diversified: list[SearchResult] = []
    max_per_domain = 1

    while len(diversified) < num_results:
        added_this_round = False
        for domain in domain_order:
            domain_results = by_domain[domain]
            if len(domain_results) >= max_per_domain:
                diversified.append(domain_results[max_per_domain - 1])
                added_this_round = True
                if len(diversified) == num_results:
                    break
        if len(diversified) == num_results or not added_this_round:
            break
        max_per_domain += 1

    return tuple(diversified[:num_results])


@lru_cache(maxsize=128)
def _search_web_cached(query: str, num_results: int, api_key: str) -> tuple[SearchResult, ...]:
    if not api_key:
        raise SearchError(
            "TAVILY_API_KEY is missing from your .env file. "
            "Get a free key (1000 searches/month) at https://app.tavily.com",
            status_code=401,
        )

    try:
        client = TavilyClient(api_key=api_key)
        response = client.search(query=query, max_results=min(max(num_results * 3, num_results), 15), search_depth="basic")
    except InvalidAPIKeyError:
        raise SearchError(
            "Your TAVILY_API_KEY is invalid or expired. "
            "Sign in at https://app.tavily.com and copy your API key from the dashboard, "
            "then update TAVILY_API_KEY in your .env file.",
            status_code=401,
        )
    except UsageLimitExceededError:
        raise SearchError(
            "Your Tavily free tier quota is exhausted (1000 searches/month). "
            "Check your usage or upgrade at https://app.tavily.com",
            status_code=429,
        )
    except Exception as e:
        raise SearchError(f"Tavily search error: {str(e)}", status_code=502)

    raw_results = tuple(
        SearchResult(
            title=r.get("title", ""),
            url=r.get("url", ""),
            snippet=r.get("content", ""),
        )
        for r in response.get("results", [])
        if r.get("url")
    )
    return _diversify_results(raw_results, num_results)


def search_web(query: str, num_results: int = 8) -> list[SearchResult]:
    key = os.getenv("TAVILY_API_KEY", "")
    return list(_search_web_cached(query.strip(), num_results, key))
