"""Bước 1: chuẩn bị tạo ảnh. Chạy từ thư mục agent:

  .venv\\Scripts\\python.exe scripts\\thiet_lap_anh.py

- Tạo .env từ .env.example nếu chưa có.
- Chép CLOUDFLARE_ACCOUNT_ID và CLOUDFLARE_API_TOKEN từ .env của nepsongxanh,
  chỉ khi hai ô này còn trống. Không sửa file của nepsongxanh, không in giá trị.
- Chép claude_setup/settings.json vào .claude nếu chưa có.
- Tạo thử một ảnh vào outputs/agent-1/test/images/thu-anh.jpg.
"""
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values, set_key

PROJECT = Path(__file__).resolve().parent.parent
SOURCE = PROJECT.parent / "Agent viết bài SEO (nepsongxanh.wordpress.com)" / ".env"
KEYS = ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN")
TEST_IMAGE = "outputs/agent-1/test/images/thu-anh.jpg"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    env = PROJECT / ".env"
    if not env.exists():
        shutil.copyfile(PROJECT / ".env.example", env)
        print("Đã tạo .env")

    current = dotenv_values(env, encoding="utf-8")
    source = dotenv_values(SOURCE, encoding="utf-8-sig") if SOURCE.exists() else {}
    for key in KEYS:
        if (current.get(key) or "").strip():
            print(f"{key}: đã có sẵn, giữ nguyên")
        elif (source.get(key) or "").strip():
            set_key(env, key, source[key].strip(), quote_mode="never", encoding="utf-8")
            print(f"{key}: đã chép từ nepsongxanh")
        else:
            print(f"{key}: không tìm thấy ở nepsongxanh. Mở .env, điền tay rồi chạy lại.")
            return 1

    settings = PROJECT / ".claude" / "settings.json"
    if not settings.exists():
        settings.parent.mkdir(exist_ok=True)
        shutil.copyfile(PROJECT / "claude_setup" / "settings.json", settings)
        print("Đã tạo .claude/settings.json")

    print("Đang tạo ảnh thử...", flush=True)
    return subprocess.call([
        sys.executable, str(PROJECT / "scripts" / "cf_generate_image.py"),
        "--prompt", "A clean bright Vietnamese home kitchen, stainless steel pot drying beside the sink",
        "--out", TEST_IMAGE,
    ])


if __name__ == "__main__":
    sys.exit(main())
