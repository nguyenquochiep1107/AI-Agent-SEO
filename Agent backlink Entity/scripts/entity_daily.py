"""Lượt chạy hằng ngày 09:00 của Agent backlink Entity (D-0050).

Ba bước, Claude viết bài ở giữa bước 1 và bước 2:

    python scripts/entity_daily.py plan            # lấy các dòng đến lịch hôm nay → runtime/entity-daily/<ngày>/plan.json
    (Claude đọc plan.json, viết outputs/approved_posts/<ngày>/<MÃ BÀI>.json theo Skills/)
    python scripts/entity_daily.py publish --confirm-daily <ngày>   # đăng lần lượt, cách nhau 5 phút
    python scripts/entity_daily.py record          # ghi link + trạng thái từ biên nhận vào sheet, marker hoàn tất

Không in token. Không ghi gì lên nền tảng nếu thiếu --confirm-daily đúng ngày.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

VN = timezone(timedelta(hours=7))
WORKBOOK = ROOT / "Quản lý backlink" / "Quản lý backlink Entity" / "Tháng 12-2026" / "Quản lý backlink Entity.xlsx"
RUNTIME = ROOT / "runtime" / "entity-daily"
PACKAGES = ROOT / "outputs" / "approved_posts"
SHEET = "KIEM_SOAT_BACKLINK"
GAP_SECONDS = 300
ORDER = ("tumblr", "threads", "linkedin", "pinterest", "band")
# Cột KIEM_SOAT_BACKLINK (1-based)
C_TIME, C_PLATFORM, C_CODE, C_URL, C_KEYWORD, C_LINK, C_STATUS, C_PLAN, C_NOTE, C_ATYPE, C_ANCHOR, C_INDEX = 2, 3, 6, 7, 8, 9, 10, 11, 14, 15, 16, 17
WAITING = ("Chờ viết", "Chờ duyệt", "Đã duyệt")


def today_vn() -> str:
    return datetime.now(VN).date().isoformat()


def lock_file(path: Path = WORKBOOK) -> Path:
    return path.with_name("~$" + path.name)


def as_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def load(path: Path = WORKBOOK, data_only: bool = False):
    import openpyxl
    return openpyxl.load_workbook(path, data_only=data_only)


def build_plan(wb, day: str) -> dict:
    ws = wb[SHEET]
    gop = {}
    if "GOP_URL" in wb.sheetnames:
        g = wb["GOP_URL"]
        for r in range(2, g.max_row + 1):
            code = g.cell(r, 1).value
            if code:
                gop[str(code)] = {"title": g.cell(r, 5).value, "keywords": g.cell(r, 6).value}
    d = date.fromisoformat(day)
    items, missed, history = [], [], {}
    for r in range(2, ws.max_row + 1):
        code = ws.cell(r, C_CODE).value
        if not code:
            continue
        row = {"row": r, "code": str(code), "platform": str(ws.cell(r, C_PLATFORM).value or "").strip().lower(),
               "target_url": ws.cell(r, C_URL).value, "anchor_keyword": ws.cell(r, C_KEYWORD).value,
               "anchor_type": ws.cell(r, C_ATYPE).value, "status": ws.cell(r, C_STATUS).value}
        planned = as_date(ws.cell(r, C_PLAN).value)
        if row["status"] == "Đã đăng":
            history.setdefault(row["code"], []).append({"platform": row["platform"], "anchor": ws.cell(r, C_ANCHOR).value,
                                                        "note": ws.cell(r, C_NOTE).value})
        elif planned == d and row["status"] in WAITING:
            items.append(row)
        elif planned and planned < d and row["status"] in WAITING:
            missed.append({k: row[k] for k in ("row", "code", "platform")} | {"planned": planned.isoformat()})
    rank = {p: i for i, p in enumerate(ORDER)}
    # Xen kẽ nền tảng: lần thứ n của mỗi nền tảng đi theo vòng.
    seen: dict[str, int] = {}
    for it in sorted(items, key=lambda x: x["row"]):
        it["_round"] = seen.get(it["platform"], 0)
        seen[it["platform"]] = it["_round"] + 1
    items.sort(key=lambda x: (x["_round"], rank.get(x["platform"], 99), x["row"]))
    for it in items:
        it.pop("_round")
        it["package"] = f"outputs/approved_posts/{day}/{it['code']}.json"
        it.update(gop.get(it["code"], {}))
        it["history"] = history.get(it["code"], [])
    return {"date": day, "workbook": str(WORKBOOK.relative_to(ROOT)), "items": items, "missed": missed}


def write_marker(day: str, name: str, data: dict) -> Path:
    folder = RUNTIME / day
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def cmd_plan(day: str) -> int:
    if (RUNTIME / day / "AUTOMATION_COMPLETED.json").exists():
        print(f"Đã chạy xong ngày {day} — dừng (không chạy lại).")
        return 3
    if lock_file().exists():
        write_marker(day, "AUTOMATION_STARTED.json", {"status": "BLOCKED_WORKBOOK_LOCKED", "at": datetime.now(VN).isoformat(timespec="seconds")})
        print("BLOCKED_WORKBOOK_LOCKED: file Excel đang mở, hãy đóng Excel rồi chạy lại.")
        return 2
    plan = build_plan(load(), day)
    write_marker(day, "AUTOMATION_STARTED.json", {"status": "STARTED", "at": datetime.now(VN).isoformat(timespec="seconds"), "runner": "claude-code"})
    path = write_marker(day, "plan.json", plan)
    print(f"Ngày {day}: {len(plan['items'])} bài đến lịch, {len(plan['missed'])} bài lỡ lịch các ngày trước.")
    for it in plan["items"]:
        print(f"   {it['code']:<8} {it['platform']:<9} {it['anchor_type']}  → {it['package']}")
    print(f"Kế hoạch: {path.relative_to(ROOT)}")
    return 0


def read_plan(day: str) -> dict:
    path = RUNTIME / day / "plan.json"
    if not path.exists():
        raise SystemExit(f"Chưa có {path.relative_to(ROOT)} — chạy bước plan trước.")
    return json.loads(path.read_text(encoding="utf-8"))


def cmd_publish(day: str, confirm: str, gap: int = GAP_SECONDS, sleep=time.sleep) -> int:
    import publish_approved as pa
    plan = read_plan(day)
    if confirm != day:
        print(f"XEM TRƯỚC. Muốn đăng thật: --confirm-daily {day}")
    failures = 0
    sent = 0
    for it in plan["items"]:
        pkg = ROOT / it["package"]
        if not pkg.exists():
            print(f"   {it['code']} {it['platform']}: THIẾU gói bài {it['package']} — bỏ qua")
            failures += 1
            continue
        data = json.loads(pkg.read_text(encoding="utf-8"))
        if data.get("lan") != day or it["platform"] not in data.get("posts", {}):
            print(f"   {it['code']} {it['platform']}: gói bài sai ngày (lan) hoặc thiếu nền tảng — bỏ qua")
            failures += 1
            continue
        args = [str(pkg), "--only", it["platform"]]
        if confirm == day:
            receipt = pa.receipt_path(data, it["platform"])
            already = receipt.exists() and json.loads(receipt.read_text(encoding="utf-8")).get("status") == "DA_DANG"
            if sent and not already:
                sleep(gap)
            args += ["--confirm", data["code"]]
            if not already:
                sent += 1
        if pa.main(args) != 0:
            failures += 1
    return 1 if failures else 0


def cmd_record(day: str) -> int:
    import publish_approved as pa
    plan = read_plan(day)
    if lock_file().exists():
        print("BLOCKED_WORKBOOK_LOCKED: file Excel đang mở, hãy đóng Excel rồi chạy lại record.")
        return 2
    backup = WORKBOOK.with_name(WORKBOOK.name + f".bak-{day.replace('-', '')}")
    if not backup.exists():
        shutil.copy2(WORKBOOK, backup)
    wb = load()
    ws = wb[SHEET]
    summary = {"posted": [], "failed": [], "not_sent": []}
    for it in plan["items"]:
        pkg_path = ROOT / it["package"]
        if not pkg_path.exists():
            summary["not_sent"].append(it["code"] + " " + it["platform"])
            continue
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
        receipt = pa.receipt_path(pkg, it["platform"])
        rec = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else {}
        r = it["row"]
        if ws.cell(r, C_CODE).value != it["code"] or str(ws.cell(r, C_PLATFORM).value).lower() != it["platform"]:
            print(f"   dòng {r} không còn khớp {it['code']} {it['platform']} — không ghi")
            summary["failed"].append(f"{it['code']} {it['platform']}: dòng sheet đã đổi")
            continue
        if rec.get("status") == "DA_DANG":
            post = pkg["posts"][it["platform"]]
            ws.cell(r, C_TIME).value = datetime.fromisoformat(rec["published_at"]).replace(tzinfo=None, second=0, microsecond=0)
            ws.cell(r, C_LINK).value = public_url(it["platform"], rec)
            ws.cell(r, C_STATUS).value = "Đã đăng"
            ws.cell(r, C_ANCHOR).value = post.get("anchor") or pkg.get("anchor_text") or pkg.get("anchor_keyword")
            ws.cell(r, C_INDEX).value = "Chưa kiểm tra"
            note = f"Góc: {pkg.get('angle', '')}. Lượt tự động 09:00 ngày {day} (D-0050)."
            if it["platform"] == "linkedin":
                note += " LinkedIn không đọc lại được qua API, chờ anh Hiệp xác nhận bằng link."
            ws.cell(r, C_NOTE).value = note
            summary["posted"].append(f"{it['code']} {it['platform']}: {ws.cell(r, C_LINK).value}")
        elif rec.get("status") in ("LOI", "DANG_GUI"):
            ws.cell(r, C_STATUS).value = "Lỗi"
            ws.cell(r, C_NOTE).value = f"Lượt {day}: {rec.get('status')} — {rec.get('error', 'gửi dở, cần kiểm tra trên nền tảng')}"
            summary["failed"].append(f"{it['code']} {it['platform']}: {rec.get('error', rec.get('status'))}")
        else:
            summary["not_sent"].append(it["code"] + " " + it["platform"])
    wb.save(WORKBOOK)
    done = {"status": "COMPLETED" if not summary["failed"] and not summary["not_sent"] else "COMPLETED_WITH_ISSUES",
            "at": datetime.now(VN).isoformat(timespec="seconds"), "missed_earlier_days": plan["missed"], **summary}
    write_marker(day, "AUTOMATION_COMPLETED.json", done)
    print(json.dumps(done, ensure_ascii=False, indent=2))
    return 0


def public_url(platform: str, rec: dict) -> str:
    url = rec.get("url", "")
    if platform == "tumblr" and "/blog/view/" in url:
        return url.replace("/blog/view/", "/")
    return url


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=("plan", "publish", "record"))
    ap.add_argument("--date", default=None, help="YYYY-MM-DD, mặc định hôm nay giờ VN")
    ap.add_argument("--confirm-daily", default="", help="gõ đúng ngày để đăng thật")
    args = ap.parse_args(argv)
    day = args.date or today_vn()
    if args.step == "plan":
        return cmd_plan(day)
    if args.step == "publish":
        return cmd_publish(day, args.confirm_daily)
    return cmd_record(day)


if __name__ == "__main__":
    raise SystemExit(main())
