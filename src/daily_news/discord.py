from __future__ import annotations

import re

import requests

from .models import REGIONS, Edition
from .render import numbered, title_line

LIMIT = 1900  # Discord giới hạn 2000 ký tự mỗi tin nhắn


def _chunks(text: str) -> list[str]:
    out, cur = [], ""
    for line in text.split("\n"):
        if len(cur) + len(line) + 1 > LIMIT and cur:
            out.append(cur)
            cur = ""
        cur += line[: LIMIT - 1] + "\n"
    if cur.strip():
        out.append(cur)
    return out


def build_messages(ed: Edition, site_url: str) -> list[str]:
    """Ba tin nhắn: Việt Nam, Nhật Bản, Thế giới. Tin đầu kèm thị trường, tin cuối kèm link trang đầy đủ."""
    header = f"**{title_line(ed)}**"
    if ed.degraded:
        header += "\n_Bản rút gọn: AI không dùng được sáng nay, tiêu đề chưa dịch._"
    if ed.headline:
        header += f"\n{ed.headline}"
    market = [f"{m['label']} {m['value']} {m['delta']}".strip() for m in ed.market if m.get("raw") is not None]
    weather = [f"{w['city']} {w['temp']}" for w in ed.weather if w.get("range")]
    msgs = []
    for idx, region in enumerate(REGIONS):
        lines = [f"**{region.upper()}**"] if idx else [header, "", f"**{region.upper()}**"]
        if idx == 0:
            if weather:
                lines.insert(-1, "Thời tiết: " + " · ".join(weather))
            if market:
                lines.insert(-1, "Thị trường: " + " · ".join(market))
        topic = None
        for r, t, n, s in numbered(ed):
            if r != region:
                continue
            if t != topic:
                lines.append(f"*{t}*")
                topic = t
            prefix = "Cập nhật: " if s.update else ""
            url = s.sources[0]["url"] if s.sources else site_url
            title = re.sub(r"[\[\]()<>`*_~|]", "", f"{prefix}{s.title}")
            lines.append(f"{n}. [{title}](<{url}>)")
        if idx == len(REGIONS) - 1:
            lines += ["", f"Bản đầy đủ có tóm tắt: {site_url}"]
        msgs.extend(_chunks("\n".join(lines)))
    return msgs


def post(webhook_url: str, messages: list[str], http=requests) -> None:
    for m in messages:
        r = http.post(webhook_url, json={"content": m, "allowed_mentions": {"parse": []}}, timeout=20)
        r.raise_for_status()
