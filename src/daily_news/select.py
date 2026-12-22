from __future__ import annotations

import re
import unicodedata

from .models import REGIONS, TOPICS, Article, Edition, Story

_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_MD = re.compile(r"[\[\]()<>`*_|]")


def sanitize(text: str) -> str:
    """Bỏ link và ký tự định dạng trong chữ do AI viết: link chỉ được đến từ bài gốc."""
    text = _URL.sub("", str(text))
    text = _MD.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def drop_repeats(stories: list[Story], previous_titles: list[str]) -> list[Story]:
    """Tin trùng tiêu đề với hôm qua mà AI không đánh dấu Cập nhật thì bỏ."""
    seen = {_norm(t) for t in previous_titles}
    return [s for s in stories if s.update or _norm(s.title) not in seen]


def parse_stories(data: dict, articles: list[Article]) -> tuple[str, list[Story]]:
    """Kiểm tra JSON của AI. Link luôn lấy từ bài gốc, không bao giờ từ AI."""
    by_id = {a.id: a for a in articles}
    stories: list[Story] = []
    for raw in data.get("stories", []) if isinstance(data, dict) else []:
        try:
            region, topic = raw["region"], raw["topic"]
            title, summary = sanitize(raw["title"]), sanitize(raw["summary"])
            ids = [i for i in raw["article_ids"] if i in by_id]
            importance = float(raw.get("importance", 5))
        except (KeyError, TypeError, ValueError):
            continue
        if region not in REGIONS or topic not in TOPICS or not title or not ids:
            continue
        sources: list[dict] = []
        names: set[str] = set()
        for i in ids:
            a = by_id[i]
            if a.source not in names:
                names.add(a.source)
                sources.append({"name": a.source, "url": a.link})
        importance = max(1.0, min(10.0, importance))
        score = importance + 2 * (len(sources) - 1)
        stories.append(
            Story(
                region=region,
                topic=topic,
                title=title[:140],
                summary=summary[:400],
                sources=sources,
                score=score,
                update=bool(raw.get("update", False)),
            )
        )
    headline = sanitize(data.get("headline", ""))[:200] if isinstance(data, dict) else ""
    return headline, stories


def select_stories(stories: list[Story], per_region: dict, per_topic: int, xa_hoi_per_region: int) -> list[Story]:
    """Mỗi khu vực lấy các tin điểm cao nhất, giới hạn theo chủ đề; xếp theo khu vực rồi chủ đề."""
    picked: list[Story] = []
    for region in REGIONS:
        pool = sorted((s for s in stories if s.region == region), key=lambda s: -s.score)
        counts: dict[str, int] = {}
        chosen: list[Story] = []
        for s in pool:
            if len(chosen) >= per_region.get(region, 6):
                break
            cap = xa_hoi_per_region if s.topic == "Xã hội" else per_topic
            if counts.get(s.topic, 0) >= cap:
                continue
            counts[s.topic] = counts.get(s.topic, 0) + 1
            chosen.append(s)
        chosen.sort(key=lambda s: (TOPICS.index(s.topic), -s.score))
        picked.extend(chosen)
    return picked


def pick_one_minute(stories: list[Story], n: int) -> list[int]:
    order = sorted(range(len(stories)), key=lambda i: -stories[i].score)
    return sorted(order[:n])


def fallback_stories(articles: list[Article], per_region: dict, per_topic: int) -> list[Story]:
    """Khi AI lỗi: đăng tiêu đề gốc (chưa dịch) kèm link."""
    stories = []
    for a in articles:
        stories.append(
            Story(
                region=a.region,
                topic=a.topic or "Xã hội",
                title=sanitize(a.title),
                summary="",
                sources=[{"name": a.source, "url": a.link}],
                score=1.0,
            )
        )
    return select_stories(stories, per_region, per_topic, xa_hoi_per_region=2)


def make_edition(date: str, headline: str, stories: list[Story], one_minute_n: int, **kw) -> Edition:
    return Edition(date=date, stories=stories, one_minute=pick_one_minute(stories, one_minute_n), headline=headline, **kw)
