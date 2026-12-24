"""Ghi kết quả một bài vào Content Plan sau khi Publisher tạo WordPress Draft.

Chỉ sửa đúng MỘT dòng theo `Mã bài` trong sheet 01_CONTENT_PLAN, chỉ các cột
agent được phép điền: Tiêu đề, Meta description, Ảnh: URL/tệp, ALT ảnh,
Link bài viết, Trạng thái. Không đụng Ngày đăng, Danh mục, Từ khóa, GEO, Outline.
Tự sao lưu file trước khi ghi vào outputs/agent-1/<Mã bài>/.

Cách dùng (từ folder agent):
  .venv\\Scripts\\python.exe scripts\\update_content_plan.py --code test
Mặc định đọc outputs/agent-1/<code>/post_config.json và PUBLISH_RESULT.json.
"""
from __future__ import annotations
import argparse, json, shutil, sys
from datetime import datetime
from pathlib import Path
import openpyxl

PROJECT = Path(__file__).resolve().parent.parent
PLAN = PROJECT / "Content plant" / "NEPSONGXANH_AGENT1_CONTENT_PLAN_SEO_GEO.xlsx"
SHEET = "01_CONTENT_PLAN"
COLS = {
    "title": "Tiêu đề (Codex điền)",
    "meta": "Meta description (Codex điền)",
    "img": "Ảnh: URL/tệp (Codex điền)",
    "alt": "ALT ảnh (Codex điền)",
    "link": "Link bài viết (Codex điền)",
    "status": "Trạng thái",
}
STATUS_BY_WP = {"draft": "NHÁP WP", "future": "ĐÃ DUYỆT", "publish": "ĐÃ ĐĂNG"}


def fail(msg: str) -> None:
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False)); sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", required=True, help="Mã bài, ví dụ test, SK-01")
    ap.add_argument("--plan", default=str(PLAN))
    ap.add_argument("--dir", help="Thư mục output của bài (mặc định outputs/agent-1/<code>)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    out_dir = Path(a.dir) if a.dir else PROJECT / "outputs" / "agent-1" / a.code
    cfg = json.loads((out_dir / "post_config.json").read_text(encoding="utf-8"))
    res = json.loads((out_dir / "PUBLISH_RESULT.json").read_text(encoding="utf-8"))
    if not res.get("ok") or not res.get("post_id"):
        fail("PUBLISH_RESULT.json không có post_id hợp lệ")
    plan = Path(a.plan)
    try:  # Excel đang mở trên Windows sẽ khóa file
        with plan.open("r+b"):
            pass
    except PermissionError:
        fail(f"File đang được mở (Excel?). Đóng file rồi chạy lại: {plan}")

    wb = openpyxl.load_workbook(plan)
    ws = wb[SHEET]
    header = {str(c.value).strip(): c.column for c in ws[1] if c.value}
    missing = [v for v in list(COLS.values()) + ["Mã bài"] if v not in header]
    if missing:
        fail(f"Thiếu cột trong {SHEET}: {missing}")
    rows = [c.row for c in ws.iter_cols(min_col=header["Mã bài"], max_col=header["Mã bài"], min_row=2).__next__()
            if str(c.value or "").strip().lower() == a.code.strip().lower()]
    if len(rows) != 1:
        fail(f"Cần đúng 1 dòng Mã bài '{a.code}', tìm thấy {len(rows)}")
    r = rows[0]

    imgs = cfg["images"]
    media = res.get("media", {})
    values = {
        "title": res.get("title") or cfg["title"],
        "meta": cfg["excerpt"],
        "img": "\n".join(f"{i['file']} | media {media.get(i['file'], {}).get('id', '?')} | {media.get(i['file'], {}).get('url', '')}" for i in imgs),
        "alt": "\n".join(f"{i['file']}: {i['alt']}" for i in imgs),
        "link": f"https://nepsongxanh.wordpress.com/?p={res['post_id']}",
        "status": STATUS_BY_WP.get(str(res.get("status")).lower(), "NHÁP WP"),
    }
    if any("PENDING" in i["alt"] for i in imgs):
        fail("Còn ALT = PENDING trong post_config.json")
    before = {k: ws.cell(r, header[v]).value for k, v in COLS.items()}
    if a.dry_run:
        print(json.dumps({"ok": True, "dry_run": True, "row": r, "before": before, "after": values}, ensure_ascii=False, indent=2)); return

    backup = out_dir / f"backup_{plan.stem}_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    shutil.copy2(plan, backup)
    for k, v in values.items():
        ws.cell(r, header[COLS[k]]).value = v
    wb.save(plan)
    print(json.dumps({"ok": True, "row": r, "backup": str(backup), "before": before, "after": values}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
