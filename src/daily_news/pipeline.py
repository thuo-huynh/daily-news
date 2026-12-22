from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from . import discord, fetch, llm, market, render, select, weather
from .models import Edition


def vn_date(now: datetime, offset_hours: int) -> str:
    return (now + timedelta(hours=offset_hours)).strftime("%Y-%m-%d")


def load_previous(archive: Path, today: str) -> Edition | None:
    files = sorted(p for p in archive.glob("*.json") if p.stem < today)
    if not files:
        return None
    try:
        return Edition.from_dict(json.loads(files[-1].read_text(encoding="utf-8")))
    except (ValueError, KeyError, TypeError):
        return None


def build_site(archive: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    editions = {}
    for p in sorted(archive.glob("*.json")):
        try:
            editions[p.stem] = Edition.from_dict(json.loads(p.read_text(encoding="utf-8")))
        except (ValueError, KeyError, TypeError):
            continue
    dates = sorted(editions)
    for i, d in enumerate(dates):
        page = render.render_html(editions[d], dates[i - 1] if i else None, dates[i + 1] if i + 1 < len(dates) else None)
        (out / f"{d}.html").write_text(page, encoding="utf-8")
    if dates:
        (out / "index.html").write_text((out / f"{dates[-1]}.html").read_text(encoding="utf-8"), encoding="utf-8")
    (out / "archive.html").write_text(render.render_archive(dates), encoding="utf-8")


def run(root: Path, now: datetime | None = None, dry_run: bool = False, http=requests, env=None, sleep=time.sleep) -> Edition:
    env = os.environ if env is None else env
    now = now or datetime.now(timezone.utc)
    cfg = fetch.load_yaml(str(root / "config/settings.yml"))
    sources = fetch.load_yaml(str(root / "config/sources.yml"))["sources"]
    archive = root / "archive"
    archive.mkdir(exist_ok=True)
    today = vn_date(now, cfg["timezone_offset_hours"])
    sel = cfg["selection"]

    articles, errors = fetch.fetch_all(sources, now, cfg["window_hours"], cfg["max_items_per_feed"], http)
    prev = load_previous(archive, today)
    prev_titles = [s.title for s in prev.stories] if prev else []
    prev_raw = {m["key"]: m["raw"] for m in prev.market if m.get("raw") is not None} if prev else {}

    headline, stories, degraded = "", [], False
    api_key = env.get("GEMINI_API_KEY", "")
    if articles and api_key:
        try:
            data = llm.call_gemini(llm.build_prompt(articles, prev_titles), api_key, cfg["llm"]["models"], http, sleep)
            headline, parsed = select.parse_stories(data, articles)
            parsed = select.drop_repeats(parsed, prev_titles)
            stories = select.select_stories(parsed, sel["per_region"], sel["per_topic"], sel["xa_hoi_per_region"])
        except Exception as exc:
            errors.append(f"AI: {type(exc).__name__}: {exc}")
    elif articles:
        errors.append("AI: thiếu GEMINI_API_KEY")
    if not stories and articles:
        degraded = True
        stories = select.fallback_stories(articles, sel["per_region"], sel["per_topic"])

    market_cells, m_err = market.fetch_market(cfg["market"], prev_raw, http)
    weather_cells, w_err = weather.fetch_weather(cfg["weather"], http)
    errors += m_err + w_err

    ed = select.make_edition(
        today, headline, stories, sel["one_minute"],
        market=market_cells, weather=weather_cells, degraded=degraded,
    )
    if errors:
        ed.notes.append("Một số nguồn lỗi sáng nay: " + "; ".join(e.split(":")[0] for e in errors))
    for e in errors:
        print("WARN", e, file=sys.stderr)

    if not ed.stories:
        raise SystemExit("Không có tin nào để đăng (tất cả nguồn lỗi?)")

    (archive / f"{today}.json").write_text(json.dumps(ed.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    (archive / f"{today}.md").write_text(render.render_markdown(ed), encoding="utf-8")
    build_site(archive, root / "_site")

    webhook = env.get("DISCORD_WEBHOOK_URL", "")
    if webhook and not dry_run:
        try:
            discord.post(webhook, discord.build_messages(ed, cfg["site_url"]), http)
        except Exception as exc:
            print("WARN Discord:", type(exc).__name__, file=sys.stderr)  # không in URL webhook
    return ed
