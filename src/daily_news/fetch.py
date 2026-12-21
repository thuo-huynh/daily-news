from __future__ import annotations

import calendar
import html
import re
from datetime import datetime, timedelta, timezone

import feedparser
import requests
import yaml

from .models import REGIONS, TOPICS, Article

UA = "Mozilla/5.0 (compatible; daily-news-bot/1.0; +https://github.com/thuo-huynh/daily-news)"
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def clean_text(raw: str, limit: int = 300) -> str:
    text = html.unescape(_TAG.sub(" ", raw or ""))
    text = _WS.sub(" ", text).strip()
    return text[:limit]


def load_yaml(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _entry_time(entry) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)


def fetch_feed(src: dict, now: datetime, hours: int, max_items: int, http=requests) -> list[Article]:
    """Lấy các bài mới của một báo. Ném lỗi nếu tải được không."""
    resp = http.get(src["url"], headers={"User-Agent": UA}, timeout=20)
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    cutoff = now - timedelta(hours=hours)
    topic = src.get("topic")
    if topic is not None and topic not in TOPICS:
        topic = None
    region = src.get("region")
    if region not in REGIONS:
        region = "Thế giới"
    out: list[Article] = []
    for entry in feed.entries:
        link = (entry.get("link") or "").strip()
        title = clean_text(entry.get("title", ""), 200)
        if not title or not link.startswith(("http://", "https://")):
            continue
        when = _entry_time(entry)
        if when is not None and when < cutoff:
            continue
        out.append(
            Article(
                id=0,
                title=title,
                link=link,
                source=src["name"],
                region=region,
                topic=topic,
                snippet=clean_text(entry.get("summary", "")),
                published=when.isoformat() if when else None,
            )
        )
        if len(out) >= max_items:
            break
    return out


def fetch_all(sources: list[dict], now: datetime, hours: int, max_items: int, http=requests):
    """Trả về (danh sách bài đã đánh số, danh sách lỗi theo từng báo)."""
    articles: list[Article] = []
    errors: list[str] = []
    seen_links: set[str] = set()
    for src in sources:
        try:
            for art in fetch_feed(src, now, hours, max_items, http):
                if art.link in seen_links:
                    continue
                seen_links.add(art.link)
                articles.append(art)
        except Exception as exc:  # một báo lỗi không làm hỏng cả bản tin
            errors.append(f"{src['name']}: {type(exc).__name__}: {exc}")
    for i, art in enumerate(articles, start=1):
        art.id = i
    return articles, errors
