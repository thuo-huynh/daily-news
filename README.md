# Điểm tin sáng

Mỗi sáng lúc 5:30 (giờ Việt Nam), GitHub Actions đọc RSS của các báo Việt Nam, Nhật Bản và quốc tế, nhờ AI (Gemini, gói miễn phí) gộp tin trùng, chọn khoảng 22 tin quan trọng, dịch và tóm tắt bằng tiếng Việt. Kết quả được:

- lưu thành `archive/YYYY-MM-DD.md` và `.json` (lịch sử từng ngày),
- đăng lên GitHub Pages,
- gửi vào Discord (3 tin nhắn: Việt Nam, Nhật Bản, Thế giới).

Đầu bản tin có khung **Thời tiết** (Open-Meteo) và **Thị trường** (lấy bằng code, không qua AI). Số liệu nào không lấy được sẽ hiện "chưa có số liệu", không bao giờ đoán. Thuật ngữ dùng trong dự án nằm ở [`CONTEXT.md`](CONTEXT.md).

## Cài đặt (làm một lần)

1. Lấy khoá Gemini tại <https://aistudio.google.com/apikey>.
2. Trong repo: **Settings → Secrets and variables → Actions → New repository secret**:
   - `GEMINI_API_KEY`: khoá ở bước 1
   - `DISCORD_WEBHOOK_URL`: Discord → Cài đặt kênh → Tích hợp → Webhook → Sao chép URL
3. **Settings → Pages → Source: GitHub Actions** (GitHub Pages miễn phí cần repo ở chế độ Public).
4. **Actions → Điểm tin sáng → Run workflow** để chạy thử ngay, không cần chờ 5:30.

Thiếu khoá Gemini thì bản tin vẫn được đăng ở dạng rút gọn (tiêu đề gốc chưa dịch). Thiếu webhook thì chỉ không gửi Discord.

## Tuỳ chỉnh

- `config/sources.yml`: danh sách báo.
- `config/settings.yml`: thành phố thời tiết, số tin mỗi khu vực, model Gemini, các chỉ số thị trường.

## Chạy trên máy

```bash
pip install -r requirements.txt
python -m pytest -q
GEMINI_API_KEY=... python -m daily_news --dry-run   # không gửi Discord
```
Kết quả nằm ở `archive/` và `_site/`.

## Chưa có nguồn số liệu

Vàng SJC, vàng nhẫn và giá xăng chưa có nguồn dữ liệu đáng tin chạy được tự động, nên đang hiện "chưa có số liệu". `VN-Index` lấy từ Yahoo Finance và chưa được kiểm chứng trên CI; nếu không có dữ liệu cũng hiện "chưa có số liệu".
