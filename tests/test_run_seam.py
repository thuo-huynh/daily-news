"""Điểm kiểm thử chính: cổng `run` chạy cả Bản tin. Chỉ kiểm tra thứ nhìn thấy từ bên ngoài:
file lưu trữ, trang web, tin nhắn Discord, mã thoát và cảnh báo. Không gọi mạng thật."""
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from daily_news import pipeline

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 21, 22, 30, tzinfo=timezone.utc)  # 5:30 sáng thứ Ba 22/12 giờ Việt Nam
WEBHOOK = "https://discord.test/api/webhooks/123/SECRET-TOKEN"


def rss(*items):
    body = "".join(
        f"<item><title>{t}</title><link>{l}</link><description>{d}</description><pubDate>{p}</pubDate></item>"
        for t, l, d, p in items
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{body}</channel></rss>'.encode()


RECENT = "Mon, 21 Dec 2026 20:00:00 GMT"
OLD = "Mon, 14 Dec 2026 20:00:00 GMT"


class Resp:
    def __init__(self, content=b"", data=None, status=200):
        self.content, self._d, self.status_code = content, data, status

    def json(self):
        return self._d

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class World:
    """Thế giới giả: hai báo, Gemini, Discord, API số liệu."""

    def __init__(self):
        self.feeds = {
            "https://a.test/rss": rss(
                ("Tin A1", "https://a.test/1", "mô tả một", RECENT),
                ("Tin A2", "https://a.test/2", "mô tả hai", RECENT),
                ("Tin cũ", "https://a.test/old", "cũ", OLD),
            ),
            "https://b.test/rss": rss(("Tin B1", "https://b.test/1", "mô tả ba", RECENT)),
        }
        self.gemini = {"headline": "Một dòng", "stories": [
            {"article_ids": [1, 3], "region": "Việt Nam", "topic": "Kinh tế", "title": "Tin kinh tế VN", "summary": "Tóm tắt một.", "importance": 8},
            {"article_ids": [2], "region": "Thế giới", "topic": "Chính trị", "title": "Tin thế giới", "summary": "Tóm tắt hai.", "importance": 6},
        ]}
        self.gemini_raw = None  # nếu đặt, trả nguyên văn chuỗi này
        self.numbers_ok = True
        self.discord_down = False
        self.discord_posts = []

    def get(self, url, **kw):
        if url in self.feeds:
            v = self.feeds[url]
            if isinstance(v, Exception):
                raise v
            return Resp(v)
        if not self.numbers_ok:
            raise RuntimeError("offline")
        if "open-meteo" in url:
            return Resp(data={"current": {"temperature_2m": 18.2, "weather_code": 2},
                              "daily": {"temperature_2m_max": [22], "temperature_2m_min": [14], "precipitation_probability_max": [10]}})
        if "yahoo" in url:
            return Resp(data={"chart": {"result": [{"meta": {"regularMarketPrice": 110.0, "chartPreviousClose": 100.0}}]}})
        if "er-api" in url:
            return Resp(data={"rates": {"VND": 25000.0, "JPY": 150.0}})
        raise RuntimeError("offline " + url)

    def post(self, url, **kw):
        if "generativelanguage" in url:
            text = self.gemini_raw if self.gemini_raw is not None else json.dumps(self.gemini)
            return Resp(data={"candidates": [{"content": {"parts": [{"text": text}]}}]})
        if url == WEBHOOK:
            if self.discord_down:
                raise RuntimeError(f"down {url}")
            self.discord_posts.append(kw["json"])
            return Resp()
        raise RuntimeError("offline " + url)


@pytest.fixture
def repo(tmp_path):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    (tmp_path / "config/sources.yml").write_text(yaml.safe_dump({"sources": [
        {"name": "Báo A", "url": "https://a.test/rss", "region": "Việt Nam"},
        {"name": "Báo B", "url": "https://b.test/rss", "region": "Thế giới"},
    ]}, allow_unicode=True), encoding="utf-8")
    return tmp_path


ENV = {"GEMINI_API_KEY": "KEY-SECRET", "DISCORD_WEBHOOK_URL": WEBHOOK}


def go(repo, world, env=ENV, now=NOW):
    return pipeline.run(repo, now=now, http=world, env=dict(env), sleep=lambda s: None)


def outputs(repo, date="2026-12-22"):
    return (
        (repo / f"archive/{date}.md").read_text(encoding="utf-8"),
        (repo / "_site/index.html").read_text(encoding="utf-8"),
    )


def test_normal_run_publishes_everywhere(repo):
    w = World()
    ed = go(repo, w)
    md, page = outputs(repo)
    assert ed.date == "2026-12-22" and not ed.degraded  # 22:30 UTC là sáng ngày hôm sau giờ Việt Nam
    assert "**1. Tin kinh tế VN**" in md and "**2. Tin thế giới**" in md
    assert "[Báo A](https://a.test/1)" in md and "[Báo B](https://b.test/1)" in md  # hai báo cùng đưa
    assert "Một dòng" in page and "18°C" in page and "Hà Nội" in page
    assert len(w.discord_posts) == 3
    assert w.discord_posts[0]["allowed_mentions"] == {"parse": []}
    assert "Tin kinh tế VN" in w.discord_posts[0]["content"]
    assert "https://thuo-huynh.github.io/daily-news/" in w.discord_posts[-1]["content"]


def test_ai_returns_garbage_gives_degraded_edition(repo):
    w = World()
    w.gemini_raw = "không phải json"
    ed = go(repo, w)
    md, page = outputs(repo)
    assert ed.degraded and "Bản rút gọn" in md and "Bản rút gọn" in page
    assert "Tin A1" in md and "Tin cũ" not in md


def test_missing_key_gives_degraded_edition(repo):
    ed = go(repo, World(), env={})
    assert ed.degraded and "Tin A1" in outputs(repo)[0]


def test_invalid_region_topic_and_ids_are_dropped(repo):
    w = World()
    w.gemini["stories"] += [
        {"article_ids": [1], "region": "Sao Hỏa", "topic": "Kinh tế", "title": "Sai khu vực", "summary": "s"},
        {"article_ids": [1], "region": "Việt Nam", "topic": "Ẩm thực", "title": "Sai chủ đề", "summary": "s"},
        {"article_ids": [99], "region": "Việt Nam", "topic": "Kinh tế", "title": "Sai id", "summary": "s"},
    ]
    go(repo, w)
    md, page = outputs(repo)
    assert "Sai khu vực" not in md and "Sai chủ đề" not in md and "Sai id" not in md


def test_ai_cannot_inject_links(repo):
    w = World()
    w.gemini["stories"][0]["title"] = "Tin [bấm đây](https://evil.test/x) hay https://evil2.test"
    w.gemini["stories"][0]["summary"] = "Xem www.evil3.test và <a href='https://evil4.test'>đây</a>"
    w.gemini["headline"] = "Đọc https://evil5.test"
    w.gemini["stories"][0]["url"] = "https://evil6.test"
    go(repo, w)
    md, page = outputs(repo)
    everything = md + page + "\n".join(p["content"] for p in w.discord_posts)
    for bad in ("evil.test", "evil2", "evil3", "evil4", "evil5", "evil6"):
        assert bad not in everything


def test_feed_html_never_becomes_live_markup(repo):
    w = World()
    # &lt; trong RSS được giải mã thành ký tự "<" thật: trang phải thoát lại
    w.feeds["https://a.test/rss"] = rss(("&lt;script&gt;alert(1)&lt;/script&gt; Tin", "https://a.test/s", "&lt;img src=x onerror=alert(1)&gt;", RECENT))
    w.gemini_raw = "hỏng"  # bản rút gọn dùng tiêu đề gốc của báo
    go(repo, w)
    md, page = outputs(repo)
    assert "<script>" not in page and "<img" not in page and "onerror" not in page


def test_one_feed_down_still_publishes_and_notes_it(repo):
    w = World()
    w.feeds["https://b.test/rss"] = RuntimeError("down")
    ed = go(repo, w)
    assert ed.stories and any("Báo B" in n for n in ed.notes)
    assert "Báo B" in outputs(repo)[0]


def test_all_feeds_down_fails_without_publishing(repo):
    w = World()
    w.feeds = {k: RuntimeError("down") for k in w.feeds}
    with pytest.raises(SystemExit):
        go(repo, w)
    assert not list((repo / "archive").glob("*.json"))


def test_market_failure_shows_no_data_never_guesses(repo):
    w = World()
    w.numbers_ok = False
    go(repo, w)
    ed = json.loads((repo / "archive/2026-12-22.json").read_text(encoding="utf-8"))
    assert all(m["value"] == "chưa có số liệu" for m in ed["market"])
    assert all(m["raw"] is None for m in ed["market"])
    assert "chưa có số liệu" in outputs(repo)[1]


def test_market_numbers_use_vietnamese_format_and_change(repo):
    go(repo, World())
    ed = json.loads((repo / "archive/2026-12-22.json").read_text(encoding="utf-8"))
    cells = {m["key"]: m for m in ed["market"]}
    assert cells["usdvnd"]["value"] == "25.000"
    assert cells["nikkei"]["value"] == "110,00 điểm" and cells["nikkei"]["delta"] == "▲ 10,00%"
    assert cells["sjc"]["value"] == "chưa có số liệu"  # chưa có nguồn: không đoán


def test_repeat_of_yesterday_is_dropped_unless_updated(repo):
    w = World()
    go(repo, w, now=datetime(2026, 12, 20, 22, 30, tzinfo=timezone.utc))  # bản tin 2026-12-21
    # hôm sau: AI đưa lại tin kinh tế VN (không cập nhật) và tin thế giới (có cập nhật)
    w.gemini["stories"][1]["update"] = True
    go(repo, w)
    md, _ = outputs(repo)
    assert "Tin kinh tế VN" not in md
    assert "Cập nhật: Tin thế giới" in md
    assert "Cập nhật: Tin thế giới" in "\n".join(p["content"] for p in w.discord_posts)


def test_no_previous_edition_runs_normally(repo):
    assert "Tin kinh tế VN" in (go(repo, World()) and outputs(repo)[0])


def test_discord_down_still_publishes_and_never_leaks_webhook(repo, capsys):
    w = World()
    w.discord_down = True
    go(repo, w)
    assert (repo / "_site/index.html").exists() and (repo / "archive/2026-12-22.md").exists()
    err = capsys.readouterr().err
    assert "SECRET-TOKEN" not in err and "KEY-SECRET" not in err


def test_discord_messages_never_exceed_limit(repo):
    w = World()
    w.gemini["stories"] = [
        {"article_ids": [1], "region": "Việt Nam", "topic": "Kinh tế", "title": "T" * 100 + str(i), "summary": "s", "importance": 5}
        for i in range(30)
    ]
    sel = yaml.safe_load((repo / "config/settings.yml").read_text(encoding="utf-8"))
    sel["selection"]["per_region"]["Việt Nam"] = 30
    sel["selection"]["per_topic"] = 30
    (repo / "config/settings.yml").write_text(yaml.safe_dump(sel, allow_unicode=True), encoding="utf-8")
    go(repo, w)
    assert w.discord_posts and all(len(p["content"]) <= 2000 for p in w.discord_posts)


def test_rerun_same_day_overwrites(repo):
    w = World()
    go(repo, w)
    w.gemini["headline"] = "Dòng mới"
    go(repo, w)
    assert len(list((repo / "archive").glob("*.json"))) == 1
    assert "Dòng mới" in outputs(repo)[1]


def test_dry_run_sends_nothing(repo):
    w = World()
    pipeline.run(repo, now=NOW, dry_run=True, http=w, env=dict(ENV), sleep=lambda s: None)
    assert w.discord_posts == []
