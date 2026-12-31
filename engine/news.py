"""News ingestion and evidence normalization.

Supports NewsAPI when configured and local JSON article batches for reproducible runs.
RSS can be added as another provider without changing the creator/player contracts.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import date, datetime, timezone
from pathlib import Path
import json
import urllib.parse
import urllib.request

@dataclass
class Article:
    title: str
    url: str
    published_date: str
    topic: str
    description: str = ""
    content: str = ""
    source_name: str = ""

    def to_dict(self):
        return asdict(self)

def normalize_topic(text: str) -> str:
    t = text.lower()
    if any(x in t for x in ("cricket", "football", "sport", "match", "tournament", "athlete", "olympic")):
        return "sports"
    if any(x in t for x in ("film", "movie", "music", "actor", "actress", "singer", "album", "celebrity", "cinema")):
        return "entertainment"
    if any(x in t for x in ("government", "minister", "election", "court", "policy", "business", "technology", "tech", "economy", "market")):
        return "current_affairs"
    return "other"

def load_articles(path: str | Path, expected_date: str | None = None) -> list[Article]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = raw.get("articles", raw) if isinstance(raw, dict) else raw
    result = []
    for item in rows:
        published = str(item.get("published_date") or item.get("publishedAt", ""))[:10]
        article = Article(
            title=item["title"].strip(),
            url=item["url"].strip(),
            published_date=published,
            topic=item.get("topic") or normalize_topic(item["title"] + " " + item.get("description", "")),
            description=item.get("description", "") or "",
            content=item.get("content", "") or "",
            source_name=item.get("source_name", "")
        )
        if article.url.startswith("http") and article.title and (not expected_date or article.published_date == expected_date):
            result.append(article)
    return result

def fetch_newsapi(day: str, api_key: str, language: str = "en") -> list[Article]:
    """Fetch dated articles. NewsAPI historical access depends on the account plan."""
    params = urllib.parse.urlencode({
        "q": "India OR world OR technology OR sports OR entertainment",
        "from": day, "to": day, "language": language,
        "sortBy": "relevancy", "pageSize": 100, "apiKey": api_key
    })
    req = urllib.request.Request("https://newsapi.org/v2/everything?" + params,
                                 headers={"User-Agent": "CrosswordIQ/1.0"})
    with urllib.request.urlopen(req, timeout=25) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if payload.get("status") != "ok":
        raise RuntimeError(f"NewsAPI error: {payload}")
    articles = []
    for row in payload.get("articles", []):
        published = str(row.get("publishedAt", ""))[:10]
        title = row.get("title") or ""
        desc = row.get("description") or ""
        content = row.get("content") or ""
        if published == day and title and row.get("url", "").startswith("http"):
            articles.append(Article(title, row["url"], published,
                                    normalize_topic(title + " " + desc),
                                    desc, content, (row.get("source") or {}).get("name", "")))
    return articles

def save_articles(path: str | Path, articles: list[Article]):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps({"articles": [a.to_dict() for a in articles]},
                                     indent=2, ensure_ascii=False), encoding="utf-8")
