from __future__ import annotations

import re
import unicodedata

from .models import REGIONS, TOPICS, Article, Edition, Story

_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_MD = re.compile(r"[\[\]()<>`*_|]")


def sanitize(text: str) -> str:
    """Bỏ link và ký tự định dạng trong chữ lấy từ RSS: link chỉ được đến từ bài gốc."""
    text = _URL.sub("", str(text))
    text = _MD.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def drop_repeats(stories: list[Story], previous_titles: list[str]) -> list[Story]:
    """Tin trùng tiêu đề với hôm qua thì bỏ, không đăng lại."""
    seen = {_norm(t) for t in previous_titles}
    return [s for s in stories if _norm(s.title) not in seen]


_KEYWORDS = {
    "Thể thao": ("bóng đá", "thể thao", "world cup", "sea games", "olympic", "v-league", "tennis", "football",
                 "soccer", "premier league", "nba", "baseball", "marathon", "championship", "sports", "match",
                 "tournament", "coach", "goal", "league"),
    "Công nghệ": ("công nghệ", "trí tuệ nhân tạo", " ai ", "chip", "smartphone", "iphone", "apple", "google",
                  "microsoft", "robot", "internet", "phần mềm", "an ninh mạng", "tech", "software", "cyber",
                  "semiconductor", "startup", "openai"),
    "Kinh tế": ("kinh tế", "giá ", "ngân hàng", "lãi suất", "chứng khoán", "xuất khẩu", "thuế", "doanh nghiệp",
                "lạm phát", "gdp", "economy", "market", "stock", "bank", "inflation", "tariff", "trade", "yen",
                "oil", "price", "billion", "business"),
    "Chính trị": ("chính phủ", "quốc hội", "thủ tướng", "chủ tịch", "bầu cử", "ngoại giao", "đại sứ", "tổng thống",
                  "government", "minister", "president", "election", "parliament", "diet", "war", "ceasefire",
                  "sanction", "summit", "treaty", "military", "talks"),
}


def guess_topic(article: Article) -> str:
    """Chủ đề: lấy theo feed chuyên đề nếu có, không thì đoán theo từ khoá trong tiêu đề; không đoán được thì Xã hội."""
    if article.topic:
        return article.topic
    text = f" {article.title.lower()} "
    for topic, words in _KEYWORDS.items():
        if any(w in text for w in words):
            return topic
    return "Xã hội"


def _tokens(text: str) -> frozenset[str]:
    return frozenset(w for w in _norm(text).split() if len(w) > 2)


def _similar(a: frozenset[str], b: frozenset[str]) -> bool:
    if len(a) < 3 or len(b) < 3:
        return a == b
    return len(a & b) / len(a | b) >= 0.6


def build_stories(articles: list[Article]) -> list[Story]:
    """Gộp các bài cùng khu vực có tiêu đề gần giống nhau thành một Tin; nhiều báo cùng đưa thì điểm cao hơn."""
    groups: list[tuple[frozenset[str], list[Article]]] = []
    for a in articles:
        tok = _tokens(a.title)
        for gtok, members in groups:
            if members[0].region == a.region and _similar(tok, gtok):
                if all(m.source != a.source for m in members):
                    members.append(a)
                break
        else:
            groups.append((tok, [a]))
    stories = []
    for _, members in groups:
        first = members[0]
        stories.append(
            Story(
                region=first.region,
                topic=guess_topic(first),
                title=sanitize(first.title)[:140],
                summary=sanitize(first.snippet)[:220],
                sources=[{"name": m.source, "url": m.link} for m in members],
                score=1.0 + 2 * (len(members) - 1),
            )
        )
    return stories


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


def make_edition(date: str, stories: list[Story], one_minute_n: int, **kw) -> Edition:
    return Edition(date=date, stories=stories, one_minute=pick_one_minute(stories, one_minute_n), **kw)
