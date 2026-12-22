from __future__ import annotations

from dataclasses import asdict, dataclass, field

REGIONS = ("Việt Nam", "Nhật Bản", "Thế giới")
TOPICS = ("Kinh tế", "Chính trị", "Công nghệ", "Thể thao", "Xã hội")


@dataclass
class Article:
    """Bài: một bài viết của một báo."""

    id: int
    title: str
    link: str
    source: str
    region: str
    topic: str | None
    snippet: str
    published: str | None = None


@dataclass
class Story:
    """Tin: một sự kiện, gộp từ một hay nhiều bài."""

    region: str
    topic: str
    title: str
    summary: str
    sources: list[dict]  # [{"name": ..., "url": ...}]
    score: float = 0.0
    update: bool = False


@dataclass
class Edition:
    """Bản tin của một ngày."""

    date: str  # YYYY-MM-DD theo giờ Việt Nam
    stories: list[Story]
    one_minute: list[int]  # chỉ số trong `stories`
    headline: str = ""
    market: list[dict] = field(default_factory=list)
    weather: list[dict] = field(default_factory=list)
    degraded: bool = False
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Edition":
        return Edition(
            date=d["date"],
            stories=[Story(**s) for s in d.get("stories", [])],
            one_minute=list(d.get("one_minute", [])),
            headline=d.get("headline", ""),
            market=list(d.get("market", [])),
            weather=list(d.get("weather", [])),
            degraded=bool(d.get("degraded", False)),
            notes=list(d.get("notes", [])),
        )
