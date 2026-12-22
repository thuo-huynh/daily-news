import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from daily_news import pipeline

RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>Tin &amp; thử</title><link>https://x.test/a</link><description>&lt;p&gt;Mô tả&lt;/p&gt;</description><pubDate>Mon, 21 Dec 2026 01:00:00 GMT</pubDate></item>
<item><title>Tin cũ</title><link>https://x.test/old</link><pubDate>Mon, 14 Dec 2026 01:00:00 GMT</pubDate></item>
</channel></rss>""".encode()


class Resp:
    def __init__(self, content=b"", data=None, status=200):
        self.content, self._d, self.status_code = content, data, status

    def json(self):
        return self._d

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class Http:
    """Mọi báo trả về RSS mẫu, các API số liệu đều lỗi, không có Gemini key."""

    def get(self, url, **kw):
        if "vnexpress.net/rss/tin-moi" in url:
            return Resp(RSS)
        raise RuntimeError("offline")

    def post(self, *a, **k):
        raise AssertionError("không được gửi gì khi dry-run")


def test_end_to_end_degraded_without_ai(tmp_path, capsys):
    root = Path(__file__).resolve().parents[1]
    shutil.copytree(root / "config", tmp_path / "config")
    now = datetime(2026, 12, 21, 22, 30, tzinfo=timezone.utc)  # 5:30 sáng 22/12 giờ VN
    ed = pipeline.run(tmp_path, now=now, dry_run=True, http=Http(), env={})
    assert ed.date == "2026-12-22" and ed.degraded
    assert [s.title for s in ed.stories] == ["Tin & thử"]  # tin cũ bị loại
    assert (tmp_path / "archive/2026-12-22.json").exists()
    assert "Bản rút gọn" in (tmp_path / "archive/2026-12-22.md").read_text(encoding="utf-8")
    assert (tmp_path / "_site/index.html").exists() and (tmp_path / "_site/archive.html").exists()
    data = json.loads((tmp_path / "archive/2026-12-22.json").read_text(encoding="utf-8"))
    assert all(m["value"] == "chưa có số liệu" for m in data["market"])
    assert "WARN" in capsys.readouterr().err
