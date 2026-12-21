# daily-news

Bản tin điểm tin sáng hằng ngày (Việt Nam, Nhật Bản, Thế giới) bằng tiếng Việt. GitHub Actions chạy mỗi ngày, đăng lên GitHub Pages và gửi Discord. Từ vựng của dự án nằm trong `CONTEXT.md`: dùng đúng các thuật ngữ đó.

## Agent skills

### Issue tracker

Công việc được quản lý bằng GitHub Issues (dùng `gh`). See `docs/agents/issue-tracker.md`.

### Triage labels

Dùng 5 nhãn mặc định (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: một `CONTEXT.md` và `docs/adr/` ở thư mục gốc. See `docs/agents/domain.md`.
