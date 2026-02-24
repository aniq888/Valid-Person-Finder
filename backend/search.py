"""
search.py
DuckDuckGo search integration with rate limiting and error handling.
Uses the `ddgs` package (successor to `duckduckgo-search`).
"""

import time
import logging
from ddgs import DDGS

logger = logging.getLogger(__name__)

RATE_LIMIT_DELAY = 1.5  # seconds between requests
MAX_RESULTS_PER_QUERY = 8


def search_duckduckgo(query: str, max_results: int = MAX_RESULTS_PER_QUERY) -> list[dict]:
    """
    Perform a DuckDuckGo text search and return a list of results.
    Each result: {title, href, body}
    """
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        logger.info(f"DDG search '{query}' → {len(results)} results")
        return results
    except Exception as e:
        logger.warning(f"DDG search failed for '{query}': {e}")
        return []


def multi_query_search(queries: list[str]) -> list[dict]:
    """
    Run multiple query variations and aggregate results,
    de-duplicating by URL.
    """
    seen_urls = set()
    all_results = []

    for i, query in enumerate(queries):
        if i > 0:
            time.sleep(RATE_LIMIT_DELAY)

        results = search_duckduckgo(query)
        for r in results:
            url = r.get("href", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                r["query_used"] = query
                all_results.append(r)

    logger.info(f"Total unique results across {len(queries)} queries: {len(all_results)}")
    return all_results
