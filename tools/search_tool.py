from __future__ import annotations

from ddgs import DDGS
from ddgs.exceptions import DDGSException


def search_competitors(
    query: str, timeout: int = 2
) -> tuple[list[dict[str, str]], str]:
    """Try a short unauthenticated web search and return offline-safe status."""
    search_query = query.strip()
    if not search_query:
        return [], "No search query was available; offline benchmarks were used."
    try:
        results = DDGS(timeout=timeout).text(search_query, max_results=5)
        normalized = [
            {
                "title": str(item.get("title") or "Untitled result").strip(),
                "url": str(item.get("href") or item.get("url") or "").strip(),
                "snippet": str(item.get("body") or item.get("content") or "").strip(),
            }
            for item in results
            if item.get("href") or item.get("url")
        ]
        if normalized:
            return normalized, "Live DuckDuckGo results"
        return [], "No useful web results; offline category benchmarks were used."
    except (DDGSException, OSError, TimeoutError) as exc:
        return [], f"Live search unavailable ({type(exc).__name__}); offline category benchmarks were used."
