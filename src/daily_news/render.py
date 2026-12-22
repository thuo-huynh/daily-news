from __future__ import annotations

import html
from datetime import date as _date

from .models import REGIONS, TOPICS, Edition, Story

WEEKDAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


def title_line(ed: Edition) -> str:
    d = _date.fromisoformat(ed.date)
    return f"Điểm tin sáng · {WEEKDAYS[d.weekday()]}, {ed.date}"


def meta_line(ed: Edition) -> str:
    counts = {r: sum(1 for s in ed.stories if s.region == r) for r in REGIONS}
    parts = [f"{len(ed.stories)} tin"] + [f"{r} {n}" for r, n in counts.items()]
    return " · ".join(parts)


def numbered(ed: Edition):
    """Duyệt theo khu vực, chủ đề, đánh số liên tục: (khu vực, chủ đề, số, tin)."""
    n = 0
    for region in REGIONS:
        for topic in TOPICS:
            for s in ed.stories:
                if s.region == region and s.topic == topic:
                    n += 1
                    yield region, topic, n, s


def _safe_url(url: str) -> str:
    return url if url.startswith(("http://", "https://")) else "#"


def _label(s: Story) -> str:
    return "Cập nhật: " if s.update else ""


def render_markdown(ed: Edition) -> str:
    out = [f"# {title_line(ed)}", "", meta_line(ed), ""]
    if ed.degraded:
        out += ["> **Bản rút gọn:** AI không dùng được sáng nay nên tiêu đề dưới đây là bản gốc, chưa dịch.", ""]
    if ed.headline:
        out += [f"> **Hôm nay trong một dòng:** {ed.headline}", ""]
    if ed.weather:
        out += ["## Thời tiết sáng nay", ""]
        for w in ed.weather:
            extra = f" · {w['desc']} · {w['range']} · mưa {w['rain']}" if w.get("range") else ""
            out.append(f"- **{w['city']}**: {w['temp']}{extra}")
        out.append("")
    if ed.market:
        out += ["## Thị trường sáng nay", "", "| Chỉ số | Giá trị | So với hôm qua |", "|---|---:|---:|"]
        for m in ed.market:
            out.append(f"| {m['label']} | {m['value']} | {m['delta']} |")
        out.append("")
    nums = {id(s): n for _, _, n, s in numbered(ed)}
    if ed.one_minute:
        out += ["## Đọc trong 1 phút", ""]
        for i in ed.one_minute:
            s = ed.stories[i]
            out.append(f"{nums[id(s)]}. **{_label(s)}{s.title}** ({s.region} · {s.topic})")
        out.append("")
    region = topic = None
    for r, t, n, s in numbered(ed):
        if r != region:
            out += [f"## {r}", ""]
            region, topic = r, None
        if t != topic:
            out += [f"### {t}", ""]
            topic = t
        out.append(f"**{n}. {_label(s)}{s.title}**")
        if s.summary:
            out.append(s.summary)
        out.append(" · ".join(f"[{x['name']}]({_safe_url(x['url'])})" for x in s.sources))
        out.append("")
    for note in ed.notes:
        out.append(f"_{note}_")
    return "\n".join(out).rstrip() + "\n"


CSS = """
body{margin:0;background:#fff;color:#1f2328;font:16px/1.65 -apple-system,'Segoe UI',Roboto,'Be Vietnam Pro',sans-serif}
main{max-width:720px;margin:0 auto;padding:40px 20px 64px}
h1{font-size:28px;line-height:1.25;margin:0 0 8px}h2{font-size:22px;margin:32px 0 12px;padding-bottom:6px;border-bottom:1px solid #d1d9e0}
h3{font-size:17px;margin:20px 0 10px}h4{font-size:16px;margin:14px 0 2px}p{margin:0}
a{color:#0969da;text-decoration:none}a:hover{text-decoration:underline}
.muted{color:#59636e;font-size:14px}.quote{padding-left:14px;border-left:3px solid #d1d9e0;color:#59636e;margin:10px 0}
.box{border:1px solid #d1d9e0;border-radius:8px;padding:14px 16px;margin:20px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px 16px}
.grid b{display:block;font-size:15px}.up{color:#1a7f37}.down{color:#cf222e}ol{padding-left:24px}li{margin:6px 0}
"""


def _e(x) -> str:
    return html.escape(str(x), quote=True)


def _page(title: str, body: str) -> str:
    return (
        f'<!doctype html><html lang="vi"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{_e(title)}</title>'
        f"<style>{CSS}</style></head><body><main>{body}</main></body></html>"
    )


def render_html(ed: Edition, prev_date: str | None = None, next_date: str | None = None) -> str:
    b = [f"<h1>{_e(title_line(ed))}</h1>", f'<p class="muted">{_e(meta_line(ed))}</p>']
    if ed.degraded:
        b.append('<p class="quote"><b>Bản rút gọn:</b> AI không dùng được sáng nay nên tiêu đề là bản gốc, chưa dịch.</p>')
    if ed.headline:
        b.append(f'<p class="quote"><b>Hôm nay trong một dòng:</b> {_e(ed.headline)}</p>')
    b.append('<div class="box">')
    if ed.weather:
        b.append('<p class="muted"><b>Thời tiết sáng nay</b></p><div class="grid">')
        for w in ed.weather:
            sub = f"{w['desc']} · {w['range']} · mưa {w['rain']}" if w.get("range") else ""
            b.append(f'<div><span class="muted">{_e(w["city"])}</span><b>{_e(w["temp"])}</b><span class="muted">{_e(sub)}</span></div>')
        b.append("</div>")
    if ed.market:
        b.append('<p class="muted" style="margin-top:14px"><b>Thị trường sáng nay</b></p><div class="grid">')
        for m in ed.market:
            cls = "up" if m["dir"] > 0 else "down" if m["dir"] < 0 else "muted"
            b.append(
                f'<div><span class="muted">{_e(m["label"])}</span><b>{_e(m["value"])}</b>'
                f'<span class="{cls}">{_e(m["delta"])}</span></div>'
            )
        b.append("</div>")
    b.append("</div>")
    nums = {id(s): n for _, _, n, s in numbered(ed)}
    if ed.one_minute:
        b.append("<h2>Đọc trong 1 phút</h2><ol>")
        for i in ed.one_minute:
            s = ed.stories[i]
            b.append(
                f'<li value="{nums[id(s)]}"><b>{_e(_label(s) + s.title)}</b> '
                f'<span class="muted">({_e(s.region)} · {_e(s.topic)})</span></li>'
            )
        b.append("</ol>")
    region = topic = None
    for r, t, n, s in numbered(ed):
        if r != region:
            b.append(f"<h2>{_e(r)}</h2>")
            region, topic = r, None
        if t != topic:
            b.append(f"<h3>{_e(t)}</h3>")
            topic = t
        b.append(f"<h4>{n}. {_e(_label(s) + s.title)}</h4>")
        if s.summary:
            b.append(f"<p>{_e(s.summary)}</p>")
        links = " · ".join(f'<a href="{_e(_safe_url(x["url"]))}" rel="noopener">{_e(x["name"])}</a>' for x in s.sources)
        b.append(f'<p class="muted">{links}</p>')
    nav = []
    if prev_date:
        nav.append(f'<a href="{_e(prev_date)}.html">← {_e(prev_date)}</a>')
    nav.append('<a href="archive.html">Các ngày trước</a>')
    if next_date:
        nav.append(f'<a href="{_e(next_date)}.html">{_e(next_date)} →</a>')
    b.append(f'<p class="muted" style="margin-top:32px">{" · ".join(nav)}</p>')
    b.append('<p class="muted">Tổng hợp tự động mỗi sáng. Tóm tắt do AI viết, bấm tên báo để đọc bài gốc.</p>')
    return _page(title_line(ed), "".join(b))


def render_archive(dates: list[str]) -> str:
    items = "".join(f'<li><a href="{_e(d)}.html">{_e(d)}</a></li>' for d in sorted(dates, reverse=True))
    return _page("Lưu trữ", f'<h1>Các ngày trước</h1><ul>{items}</ul><p class="muted"><a href="index.html">Bản tin mới nhất</a></p>')
