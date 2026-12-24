"""Kiểm tra Content Plan so với bảng từ khóa. Chỉ đọc, không sửa file nào.

python check_content_plan.py --keywords "<bảng từ khóa.xlsx>" --plan "<content plan.xlsx>"
Thoát mã 0 khi không có lỗi, mã 1 khi có lỗi cần sửa.
"""
import argparse
import re
import sys
from collections import Counter, defaultdict

import openpyxl

ROLE_FOCUS, ROLE_SECOND = "Focus Keyword", "Secondary Keyword"
ROLE_LONG, ROLE_SPARE = "Long-tail Candidate", "Dự phòng"


def norm(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def split(value):
    return [norm(x) for x in str(value or "").split("\n") if norm(x)]


def number(value):
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    digits = re.sub(r"[.,\s]", "", str(value))
    return int(digits) if digits.isdigit() else str(value)


def table(book, sheet):
    rows = list(book[sheet].iter_rows(values_only=True))
    head = [str(h).strip() if h else "" for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:] if any(v not in (None, "") for v in r)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--keywords", required=True)
    ap.add_argument("--plan", required=True)
    a = ap.parse_args()
    kw = openpyxl.load_workbook(a.keywords, data_only=True)
    plan = openpyxl.load_workbook(a.plan, data_only=True)
    main_kw = {norm(r["Keyword"]): r for r in table(kw, "01_TU_KHOA_POST") if r.get("Keyword")}
    long_kw = {norm(r["Keyword"]): r for r in table(kw, "02_LONG_TAIL_POST") if r.get("Keyword")}
    posts = [r for r in table(plan, "01_CONTENT_PLAN") if r.get("Mã bài") and norm(r["Mã bài"]) != "test"]
    mapping = [r for r in table(plan, "03_KEYWORD_MAPPING") if r.get("Từ khóa nguyên bản")]
    errors, warnings = [], []

    for code, n in Counter(norm(p["Mã bài"]) for p in posts).items():
        if n > 1:
            errors.append(f"Mã bài lặp {n} lần: {code}")

    owner = defaultdict(list)
    for p in posts:
        code = p["Mã bài"]
        focus = split(p.get("Từ khóa chính"))
        if len(focus) != 1:
            errors.append(f"{code}: cần đúng 1 từ khóa chính, đang có {len(focus)}")
        for role, words in ((ROLE_FOCUS, focus), (ROLE_SECOND, split(p.get("Từ khóa phụ"))),
                            (ROLE_LONG, split(p.get("Long-tail Keywords")))):
            for w in words:
                owner[w].append((code, role))
        src = main_kw.get(focus[0]) if focus else None
        if src:
            if number(src.get("Viet Nam Volume")) != number(p.get("Volume từ khóa chính")):
                errors.append(f"{code}: volume không khớp bảng từ khóa ({focus[0]})")
            if norm(src.get("Difficulty")) != norm(p.get("Difficulty")):
                errors.append(f"{code}: Difficulty không khớp bảng từ khóa ({focus[0]})")
            if not number(src.get("Viet Nam Volume")):
                warnings.append(f"{code}: từ khóa chính có volume 0 hoặc trống ({focus[0]})")

    for w, uses in owner.items():
        if len(uses) > 1:
            errors.append(f"Từ khóa nằm ở nhiều bài: {w} -> {', '.join(c for c, _ in uses)}")

    seen = {}
    for r in mapping:
        w = norm(r["Từ khóa nguyên bản"])
        if w in seen:
            errors.append(f"Mapping lặp từ khóa: {w}")
        seen[w] = r
        role, code = r.get("Vai trò trong Post"), r.get("Mã bài")
        if role == ROLE_SPARE:
            if code or w in owner:
                errors.append(f"Từ Dự phòng nhưng đã gán bài: {w}")
        elif (code, role) not in owner.get(w, []):
            errors.append(f"Mapping không khớp Content Plan: {w} ({role}, {code})")
    for w in list(main_kw) + list(long_kw):
        if w not in seen:
            errors.append(f"Từ khóa trong bảng chưa có ở mapping: {w}")
    for w in owner:
        if w not in seen:
            errors.append(f"Từ khóa trong Content Plan chưa có ở mapping: {w}")

    print(f"Bài: {len(posts)} | Từ khóa: {len(main_kw)} | Long-tail: {len(long_kw)} | "
          f"Dự phòng: {sum(r.get('Vai trò trong Post') == ROLE_SPARE for r in mapping)}")
    for title, items in (("LỖI", errors), ("CẢNH BÁO", warnings)):
        print(f"{title}: {len(items)}")
        for x in items:
            print("  -", x)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
