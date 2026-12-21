from datetime import datetime, timezone

from daily_news import discord, llm, market, render, select
from daily_news.models import Article, Edition, Story


def art(i, source="A", region="Việt Nam", topic=None, title=None):
    return Article(id=i, title=title or f"Bài {i}", link=f"https://x.test/{i}", source=source, region=region, topic=topic, snippet="")


def story(region="Việt Nam", topic="Kinh tế", score=5.0, title="T", update=False):
    return Story(region=region, topic=topic, title=title, summary="S", sources=[{"name": "A", "url": "https://x.test/1"}], score=score, update=update)


def test_parse_drops_invalid_and_takes_links_from_articles():
    arts = [art(1, "A"), art(2, "B")]
    data = {
        "headline": "H",
        "stories": [
            {"article_ids": [1, 2, 99], "region": "Việt Nam", "topic": "Kinh tế", "title": "Tin", "summary": "s", "importance": 7, "url": "https://evil.test"},
            {"article_ids": [1], "region": "Sao Hỏa", "topic": "Kinh tế", "title": "x", "summary": "s"},
            {"article_ids": [99], "region": "Việt Nam", "topic": "Kinh tế", "title": "x", "summary": "s"},
            {"article_ids": [1], "region": "Việt Nam", "topic": "Kinh tế"},
        ],
    }
    headline, stories = select.parse_stories(data, arts)
    assert headline == "H" and len(stories) == 1
    s = stories[0]
    assert [x["url"] for x in s.sources] == ["https://x.test/1", "https://x.test/2"]
    assert s.score == 7 + 2  # nhiều báo cùng đưa thì điểm cao hơn


def test_parse_handles_garbage():
    assert select.parse_stories([], []) == ("", [])
    assert select.parse_stories({"stories": "x"}, [])[1] == []


def test_select_caps_per_topic_and_region():
    stories = [story(topic="Kinh tế", score=10 - i) for i in range(6)] + [story(topic="Xã hội", score=9, title=f"xh{i}") for i in range(4)]
    got = select.select_stories(stories, {"Việt Nam": 7}, per_topic=3, xa_hoi_per_region=2)
    assert len(got) == 5
    assert sum(1 for s in got if s.topic == "Kinh tế") == 3
    assert sum(1 for s in got if s.topic == "Xã hội") == 2


def test_one_minute_picks_highest_scores():
    stories = [story(score=s) for s in (1, 9, 3, 8)]
    assert select.pick_one_minute(stories, 2) == [1, 3]


def test_fallback_keeps_original_titles():
    arts = [art(1, topic="Thể thao", title="Gốc 1"), art(2, title="Gốc 2")]
    got = select.fallback_stories(arts, {"Việt Nam": 7}, 3)
    assert {s.title for s in got} == {"Gốc 1", "Gốc 2"}


def edition():
    stories = [story("Việt Nam", "Kinh tế", 9, "<b>Tin</b> & một"), story("Thế giới", "Chính trị", 8, "Tin hai", update=True)]
    return Edition(date="2026-12-21", stories=stories, one_minute=[0, 1], headline="Một dòng",
                   market=[{"key": "k", "label": "USD/VND", "value": "25.000", "delta": "▲ 0,10%", "dir": 1, "raw": 25000.0},
                           {"key": "s", "label": "Vàng SJC (bán)", "value": market.NA, "delta": "", "dir": 0, "raw": None}],
                   weather=[{"city": "Hà Nội", "temp": "18°C", "desc": "có mây", "range": "14–22°C", "rain": "10%"}])


def test_markdown_numbers_continuously_and_marks_update():
    md = render.render_markdown(edition())
    assert "**1. <b>Tin</b> & một**" in md
    assert "**2. Cập nhật: Tin hai**" in md
    assert "## Việt Nam" in md and "## Thế giới" in md


def test_html_escapes_content_and_blocks_bad_links():
    ed = edition()
    ed.stories[0].sources = [{"name": "A", "url": "javascript:alert(1)"}]
    out = render.render_html(ed)
    assert "<b>Tin</b>" not in out and "&lt;b&gt;Tin&lt;/b&gt;" in out
    assert "javascript:" not in out


def test_degraded_banner():
    ed = edition()
    ed.degraded = True
    assert "Bản rút gọn" in render.render_markdown(ed)
    assert "Bản rút gọn" in render.render_html(ed)


def test_edition_roundtrip():
    ed = edition()
    assert Edition.from_dict(ed.to_dict()).to_dict() == ed.to_dict()


def test_discord_messages_fit_limit_and_have_three_regions():
    ed = edition()
    ed.stories += [story("Nhật Bản", "Kinh tế", 5, "Tin nhật " + "x" * 100) for _ in range(40)]
    msgs = discord.build_messages(ed, "https://site.test/")
    assert all(len(m) <= 2000 for m in msgs)
    text = "\n".join(msgs)
    assert "VIỆT NAM" in text and "NHẬT BẢN" in text and "THẾ GIỚI" in text
    assert "https://site.test/" in msgs[-1]


def test_number_formatting_and_delta():
    assert market.fmt_num(1234567.891, 2) == "1.234.567,89"
    assert market.delta_text(110, 100, 2) == ("▲ 10,00%", 1)
    assert market.delta_text(100, None, 2) == ("", 0)


class FakeResp:
    def __init__(self, data, status=200):
        self._d, self.status_code = data, status

    def json(self):
        return self._d

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeHttp:
    def __init__(self, fn):
        self.fn, self.calls = fn, 0

    def post(self, *a, **k):
        self.calls += 1
        return self.fn(self.calls)


def test_market_shows_na_instead_of_guessing():
    class Boom:
        def get(self, *a, **k):
            raise RuntimeError("down")

    cells, errs = market.fetch_market([{"key": "g", "label": "Vàng", "provider": "yahoo", "symbol": "GC=F"}, {"key": "n", "label": "SJC", "provider": "none"}], http=Boom())
    assert [c["value"] for c in cells] == [market.NA, market.NA] and len(errs) == 1


def test_gemini_falls_back_to_next_model_and_retries():
    def fn(n):
        if n == 1:
            return FakeResp({}, 404)
        return FakeResp({"candidates": [{"content": {"parts": [{"text": '{"stories": []}'}]}}]})

    http = FakeHttp(fn)
    assert llm.call_gemini("p", "k", ["old", "new"], http, sleep=lambda s: None) == {"stories": []}
    assert http.calls == 2


def test_gemini_raises_when_all_fail():
    import pytest

    http = FakeHttp(lambda n: FakeResp({}, 503))
    with pytest.raises(RuntimeError):
        llm.call_gemini("p", "k", ["m"], http, sleep=lambda s: None)


def test_prompt_contains_articles_and_previous():
    p = llm.build_prompt([art(1)], ["Tin hôm qua"])
    assert "[1]" in p and "Tin hôm qua" in p and "<articles>" in p
