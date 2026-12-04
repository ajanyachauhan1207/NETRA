"""Tools any agent can use. Docstrings guide the model."""

import re
import httpx
from ddgs import DDGS


def web_search(query: str) -> str:
    """Search the web. Returns top results with title, url, snippet."""
    try:
        rows = DDGS().text(query, max_results=5)
    except Exception as e:
        return f"Search error: {e}"
    return "\n\n".join(
        f"{r['title']}\n{r['href']}\n{r['body']}" for r in rows
    ) or "No results."


def fetch_page(url: str) -> str:
    """Fetch a web page and return its plain text (first 6000 chars)."""
    try:
        r = httpx.get(url, timeout=15, follow_redirects=True)
        text = re.sub(r"<(script|style).*?</\1>", " ", r.text, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", text)[:6000]
    except Exception as e:
        return f"Fetch error: {e}"