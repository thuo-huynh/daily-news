from datetime import datetime, timezone

from daily_news import discord, market, render, select
from daily_news.models import Article, Edition, Story


def art(i, source="A", region="Việt Nam", topic=None, title=None):
    return Article(id=i, title=title or f"Bài {i}", link=f"https://x.test/{i}", source=source, region=region, topic=topic, snippet="")


def story(region="Việt Nam", topic="Kinh tế", score=5.0, title="T"):
    return Story(region=region, topic=topic, title=title, summary="S", sources=[{"name": "A", "url": "https://x.test/1"}], score=score)


def test_build_stories_merges_similar_titles_across_sources():
    arts = [
        art(1, "A", title="Giá vàng trong nước tăng mạnh sáng nay"),
        art(2, "B", title="Giá vàng trong nước tăng mạnh"),
        art(3, "A", title="Bão số 5 đổ bộ miền Trung"),
    ]
    got = select.build_stories(arts)
    assert len(got) == 2
    merged = got[0]
    assert [x["url"] for x in merged.sources] == ["https://x.test/1", "https://x.test/2"]
    assert merged.score == 3.0 and got[1].score == 1.0  # nhiều báo cùng đưa thì điểm cao hơn


def test_build_stories_never_merges_across_regions():
    arts = [art(1, "A", title="Động đất mạnh gây thiệt hại nặng"), art(2, "B", region="Nhật Bản", title="Động đất mạnh gây thiệt hại nặng")]
    assert len(select.build_stories(arts)) == 2


def test_guess_topic_uses_feed_hint_then_keywords():
    assert select.guess_topic(art(1, topic="Thể thao")) == "Thể thao"
    assert select.guess_topic(art(2, title="Ngân hàng giảm lãi suất")) == "Kinh tế"
    assert select.guess_topic(art(3, title="Chuyện bên lề")) == "Xã hội"


def test_drop_repeats_removes_yesterdays_titles():
    got = select.drop_repeats([story(title="Tin cũ!"), story(title="Tin mới")], ["tin cũ"])
    assert [s.title for s in got] == ["Tin mới"]


def test_select_caps_per_topic_and_region():
    stories = [story(topic="Kinh tế", score=10 - i) for i in range(6)] + [story(topic="Xã hội", score=9, title=f"xh{i}") for i in range(4)]
    got = select.select_stories(stories, {"Việt Nam": 7}, per_topic=3, xa_hoi_per_region=2)
    assert len(got) == 5
    assert sum(1 for s in got if s.topic == "Kinh tế") == 3
    assert sum(1 for s in got if s.topic == "Xã hội") == 2


def test_one_minute_picks_highest_scores():
    stories = [story(score=s) for s in (1, 9, 3, 8)]
    assert select.pick_one_minute(stories, 2) == [1, 3]


def edition():
    stories = [story("Việt Nam", "Kinh tế", 9, "<b>Tin</b> & một"), story("Thế giới", "Chính trị", 8, "Tin hai")]
    return Edition(date="2026-12-21", stories=stories, one_minute=[0, 1],
                   market=[{"key": "k", "label": "USD/VND", "value": "25.000", "delta": "▲ 0,10%", "dir": 1, "raw": 25000.0},
                           {"key": "s", "label": "Vàng SJC (bán)", "value": market.NA, "delta": "", "dir": 0, "raw": None}],
                   weather=[{"city": "Hà Nội", "temp": "18°C", "desc": "có mây", "range": "14–22°C", "rain": "10%"}])


def test_markdown_numbers_continuously():
    md = render.render_markdown(edition())
    assert "**1. <b>Tin</b> & một**" in md
    assert "**2. Tin hai**" in md
    assert "## Việt Nam" in md and "## Thế giới" in md


def test_html_escapes_content_and_blocks_bad_links():
    ed = edition()
    ed.stories[0].sources = [{"name": "A", "url": "javascript:alert(1)"}]
    out = render.render_html(ed)
    assert "<b>Tin</b>" not in out and "&lt;b&gt;Tin&lt;/b&gt;" in out
    assert "javascript:" not in out


def test_old_archive_with_ai_fields_still_loads():
    old = edition().to_dict()
    old.update(headline="Một dòng", degraded=True)
    old["stories"][0]["update"] = True
    assert Edition.from_dict(old).to_dict() == edition().to_dict()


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


def test_market_shows_na_instead_of_guessing():
    class Boom:
        def get(self, *a, **k):
            raise RuntimeError("down")

    cells, errs = market.fetch_market([{"key": "g", "label": "Vàng", "provider": "yahoo", "symbol": "GC=F"}, {"key": "n", "label": "SJC", "provider": "none"}], http=Boom())
    assert [c["value"] for c in cells] == [market.NA, market.NA] and len(errs) == 1
