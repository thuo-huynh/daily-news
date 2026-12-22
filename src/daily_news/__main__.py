import argparse
from pathlib import Path

from .pipeline import run


def main() -> None:
    p = argparse.ArgumentParser(description="Tạo bản tin Điểm tin sáng")
    p.add_argument("--dry-run", action="store_true", help="không gửi Discord")
    p.add_argument("--root", default=".", help="thư mục gốc của repo")
    args = p.parse_args()
    ed = run(Path(args.root).resolve(), dry_run=args.dry_run)
    print(f"Đã tạo bản tin {ed.date}: {len(ed.stories)} tin" + (" (bản rút gọn)" if ed.degraded else ""))


main()
