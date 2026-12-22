from __future__ import annotations

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; daily-news-bot/1.0)"}
NA = "chưa có số liệu"


def fmt_num(n: float, decimals: int) -> str:
    """Định dạng kiểu Việt Nam: 1.234,5"""
    s = f"{n:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def delta_text(now: float, prev: float | None, decimals: int) -> tuple[str, int]:
    if prev in (None, 0):
        return "", 0
    pct = (now - prev) / prev * 100
    if abs(pct) < 0.005:
        return "— không đổi", 0
    arrow, d = ("▲", 1) if pct > 0 else ("▼", -1)
    return f"{arrow} {fmt_num(abs(pct), 2)}%", d


def _yahoo(item: dict, http) -> tuple[float, float | None]:
    r = http.get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{item['symbol']}",
        params={"range": "5d", "interval": "1d"},
        headers=UA,
        timeout=20,
    )
    r.raise_for_status()
    meta = r.json()["chart"]["result"][0]["meta"]
    return float(meta["regularMarketPrice"]), meta.get("chartPreviousClose")


def _fx(item: dict, http) -> tuple[float, float | None]:
    r = http.get("https://open.er-api.com/v6/latest/USD", timeout=20)
    r.raise_for_status()
    rates = r.json()["rates"]
    if item["pair"] == "USDVND":
        return float(rates["VND"]), None
    if item["pair"] == "JPYVND":
        return float(rates["VND"]) / float(rates["JPY"]), None
    raise KeyError(item["pair"])


PROVIDERS = {"yahoo": _yahoo, "fx": _fx}


def fetch_market(items: list[dict], previous: dict[str, float] | None = None, http=requests):
    """Trả về (danh sách ô số liệu, lỗi). Ô nào không lấy được hiện "chưa có số liệu", không đoán."""
    previous = previous or {}
    out, errors = [], []
    for it in items:
        cell = {"key": it["key"], "label": it["label"], "value": NA, "delta": "", "dir": 0, "raw": None}
        provider = PROVIDERS.get(it["provider"])
        if provider:
            try:
                value, prev = provider(it, http)
                prev = prev if prev is not None else previous.get(it["key"])
                dec = it.get("decimals", 2)
                unit = f" {it['unit']}" if it.get("unit") else ""
                cell["value"] = fmt_num(value, dec) + unit
                cell["delta"], cell["dir"] = delta_text(value, prev, dec)
                cell["raw"] = value
            except Exception as exc:
                errors.append(f"Thị trường {it['label']}: {type(exc).__name__}: {exc}")
        out.append(cell)
    return out, errors
