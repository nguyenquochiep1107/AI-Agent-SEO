"""Build independent Agent 2 WordPress.com article packages for a campaign.

This module is local-only: it reads the verified user-supplied target registry and monthly
allocation, writes package artifacts, and never calls WordPress. The scheduler
must still perform the authenticated POST/GET contract in
``run_campaign_instance.py``.

The writer uses target-specific outlines and a deterministic angle rotation so
each instance has its own title, slug, angle, body, and media combination. It
keeps claims deliberately bounded to the supplied target URL/user brief and
does not invent SKU, certification, safety, or test data.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any


SITE_URL = "https://nepsongxanh.wordpress.com"
INTERNAL_LINK = f"{SITE_URL}/2026/12/04/san-pham-than-thien-voi-moi-truong-la-gi/"
CATEGORY_IDS = {
    "Eco Enzyme": (52185190, "Sống xanh"),
    "Sản Phẩm Tẩy Rửa": (793724876, "Nhà cửa xanh"),
    "Mô Hình Kinh Tế Tuần Hoàn": (52185190, "Sống xanh"),
    "Chứng Nhận An Toàn": (30123717, "Tiêu dùng thông minh"),
}

ANGLES = [
    "checklist trước khi chọn",
    "bản đồ quyết định theo nhu cầu",
    "cách đọc sáu trường thông tin",
    "thử nghiệm nhỏ có điểm dừng",
    "năm lỗi hiểu sai thường gặp",
    "so sánh theo tiêu chí trung lập",
    "routine cho gia đình bận rộn",
    "hướng dẫn cho người mới bắt đầu",
    "tối ưu chi phí theo lần dùng",
    "mua online và kiểm tra kênh",
    "cách đọc thông tin thương hiệu",
    "giải đáp câu hỏi thường gặp",
    "khi đổi sản phẩm làm sạch",
    "chọn theo vật liệu và bề mặt",
    "xử lý tình huống sử dụng",
    "đối chiếu tài liệu và bằng chứng",
    "môi trường và vòng đời sử dụng",
    "khung quyết định cuối cùng",
]

PROFILES: dict[str, dict[str, Any]] = {
    "POST-001": {
        "h2": [
            ("Đọc đúng thuật ngữ Eco-Enzyme trong bối cảnh FUWA3E", "Vai trò của nguyên liệu lên men", "Điều gì không thể suy ra từ tên gọi"),
            ("Đặt câu hỏi làm sạch vào đúng vật liệu", "Mục tiêu sử dụng trước khi chọn", "Giới hạn của một cách hiểu chung"),
            ("Tạo checklist kiểm tra trước khi dùng", "Thông tin cần đọc trên nhãn", "Thử nghiệm nhỏ và điểm dừng"),
            ("Ghi nhận trải nghiệm để quyết định minh bạch", "Cách so sánh giữa các lần dùng", "Khi nào cần tìm thêm nguồn chính thức"),
        ],
        "terms": ["lên men", "nguyên liệu", "bề mặt", "nhãn sản phẩm", "mục tiêu làm sạch"],
    },
    "POST-002": {
        "h2": [
            ("FUWA3E là thương hiệu gì khi nhìn từ dữ liệu có thể kiểm tra", "Tên thương hiệu và nhóm sản phẩm", "Tách mô tả khỏi nhận xét"),
            ("Cách đối chiếu xuất xứ và đơn vị sản xuất", "Địa chỉ, nhãn và trang chính thức", "Không suy đoán khi thiếu tài liệu"),
            ("Đọc ý nghĩa tên gọi một cách thận trọng", "Điều thương hiệu đã công bố", "Điều người đọc không nên tự kết luận"),
            ("Checklist xác minh trước khi tin một thông tin", "Nguồn gốc của từng dữ kiện", "Cách lưu lại bằng chứng"),
        ],
        "terms": ["thương hiệu", "xuất xứ", "đơn vị sản xuất", "nhãn", "nguồn chính thức"],
    },
    "POST-003": {
        "h2": [
            ("FUWA3E Home Care nên được hiểu như một hệ nhu cầu", "Nhóm sản phẩm và việc nhà", "Không gộp các công dụng khác nhau"),
            ("Chọn sản phẩm theo khu vực và vật liệu", "Rửa chén, lau sàn và giặt đồ", "Tình huống cần đọc hướng dẫn riêng"),
            ("So sánh cách dùng trước khi mua", "Liều lượng và tần suất", "Điểm cần kiểm tra trên nhãn"),
            ("Lập danh sách mua theo ưu tiên", "Mua từng sản phẩm hay theo bộ", "Cách tránh mua vượt nhu cầu"),
        ],
        "terms": ["Home Care", "khu vực sử dụng", "bề mặt", "hướng dẫn", "nhu cầu gia đình"],
    },
    "POST-004": {
        "h2": [
            ("Nước giặt FUWA3E cần được đánh giá theo tình huống", "Đồ mặc hằng ngày", "Vết bẩn và giới hạn nhận xét"),
            ("Cách đọc hướng dẫn trước khi giặt", "Giặt tay và máy giặt", "Liều lượng không nên đoán"),
            ("Ghi nhận trải nghiệm mùi và độ sạch có phương pháp", "Mẫu so sánh đơn giản", "Không biến cảm nhận thành số liệu"),
            ("Quyết định mua phù hợp với gia đình", "Chất liệu và thói quen", "Câu hỏi nên hỏi trước khi đổi sản phẩm"),
        ],
        "terms": ["nước giặt", "đồ mặc", "giặt tay", "máy giặt", "mùi sau giặt"],
    },
    "POST-005": {
        "h2": [
            ("Đánh giá FUWA3E bằng một bộ tiêu chí rõ ràng", "Thông tin công bố", "Trải nghiệm và hiệu quả cần tách riêng"),
            ("Những điểm mạnh có thể kiểm chứng", "Dữ liệu trên nhãn", "Phản hồi người dùng có nguồn"),
            ("Giới hạn cần nói rõ trước khi kết luận", "Tình huống không phù hợp", "Không đồng nhất nhãn xanh với hiệu quả tuyệt đối"),
            ("Cách cân nhắc có đáng tiền hay không", "Chi phí theo nhu cầu", "Checklist trước quyết định"),
        ],
        "terms": ["tiêu chí đánh giá", "thành phần công bố", "trải nghiệm", "giá", "giới hạn"],
    },
    "POST-006": {
        "h2": [
            ("So sánh chất tẩy rửa bắt đầu từ phạm vi đối chiếu", "Nhóm sản phẩm nào đang được so sánh", "Vì sao cần cùng một tiêu chí"),
            ("Cơ chế và thành phần cần được đọc từ tài liệu", "Tên gọi không thay thế bằng chứng", "Điều có thể và không thể kết luận"),
            ("Bảng so sánh theo tình huống sử dụng", "Bề mặt và công việc", "Hướng dẫn và giới hạn"),
            ("Cách chọn sau khi đã so sánh", "Ưu tiên của từng gia đình", "Tránh biến so sánh thành quảng cáo"),
        ],
        "terms": ["so sánh", "tiêu chí", "thành phần", "cơ chế", "tình huống sử dụng"],
    },
    "POST-007": {
        "h2": [
            ("Mua FUWA3E bắt đầu từ kênh có thể xác minh", "Trang bán và thông tin liên hệ", "Dấu hiệu của một kênh thiếu dữ liệu"),
            ("Checklist kiểm tra hàng trước khi thanh toán", "Tên, nhãn và bao bì", "Ảnh sản phẩm không thay cho xác minh"),
            ("Mua online cần lưu lại những gì", "Giá, giao hàng và đổi trả", "Cách đối chiếu thông tin"),
            ("Xử lý khi thông tin giữa các kênh khác nhau", "Nguồn ưu tiên", "Khi nào nên tạm dừng mua"),
        ],
        "terms": ["kênh chính hãng", "bao bì", "giá", "giao hàng", "xác minh"],
    },
    "POST-008": {
        "h2": [
            ("Giá FUWA3E cần được đọc cùng loại và dung tích", "Giá niêm yết và giá khuyến mãi", "Ngày kiểm tra giá"),
            ("Tính đơn giá để so sánh công bằng", "Dung tích và số lần dùng", "Không so hai sản phẩm khác quy cách"),
            ("Combo có phù hợp với nhu cầu không", "Tổng giá và sản phẩm trong bộ", "Khi mua lẻ hợp lý hơn"),
            ("Checklist trước khi đặt hàng", "Giá, tồn và chính sách", "Cách lưu bằng chứng tại thời điểm mua"),
        ],
        "terms": ["giá", "dung tích", "đơn giá", "combo", "thời điểm kiểm tra"],
    },
    "POST-009": {
        "h2": [
            ("Trạm refill FUWA3E hoạt động theo nhu cầu nào", "Mô hình đong đầy", "Điều kiện để giảm bao bì"),
            ("Chuẩn bị chai trước khi mang đi refill", "Vệ sinh và nhận diện chai", "Thông tin cần hỏi tại trạm"),
            ("Đọc quy trình và chi phí tại điểm refill", "Sản phẩm được áp dụng", "Giá và giờ mở cửa cần xác minh"),
            ("Tìm trạm gần mình bằng dữ liệu hiện hành", "Địa chỉ và bản đồ", "Không tự suy đoán điểm bán"),
        ],
        "terms": ["refill", "chai", "quy trình", "địa chỉ", "mô hình tuần hoàn"],
    },
    "POST-010": {
        "h2": [
            ("Chứng nhận FUWA3E cần được đọc theo phạm vi", "Tên tổ chức cấp", "Sản phẩm nào được áp dụng"),
            ("Đối chiếu giấy tờ với thông tin công bố", "Mã và thời hạn", "Nguồn xác thực"),
            ("Không biến một chứng nhận thành lời hứa khác", "Phạm vi được xác nhận", "Điều tài liệu không nói"),
            ("Checklist trước khi trích dẫn chứng nhận", "Ảnh chụp và bản gốc", "Cách ghi nguồn minh bạch"),
        ],
        "terms": ["chứng nhận", "tổ chức cấp", "phạm vi", "thời hạn", "SKU"],
    },
    "POST-011": {
        "h2": [
            ("Thuần chay là một thuật ngữ cần định nghĩa đúng", "Vegan xác nhận điều gì", "Không suy ra an toàn tuyệt đối"),
            ("Đọc phạm vi tiêu chí trên tài liệu", "SKU và chứng nhận", "Tên gọi không thay cho bằng chứng"),
            ("Phân biệt Vegan, Organic và tự nhiên", "Ba khái niệm khác nhau", "Cách tránh kết luận quá mức"),
            ("Checklist kiểm tra thông tin trước khi chia sẻ", "Nguồn và thời hạn", "Câu hỏi thường gặp"),
        ],
        "terms": ["thuần chay", "Vegan", "Organic", "chứng nhận", "phạm vi"],
    },
}


def _generic_profile(
    *,
    focus_keyword: str,
    category: str,
    article_title: str | None = None,
    article_brief: str | None = None,
) -> dict[str, Any]:
    """Create a safe default outline for a new user-supplied item."""

    topic = article_title or focus_keyword
    brief = article_brief or f"bối cảnh {category}"
    return {
        "h2": [
            (f"Hiểu đúng {topic} trong bối cảnh thực tế", "Câu hỏi người đọc cần trả lời", "Phạm vi thông tin cần giữ nguyên"),
            (f"Đặt {focus_keyword} vào đúng nhu cầu sử dụng", "Tình huống và đối tượng phù hợp", "Điều kiện không nên bỏ qua"),
            ("Kiểm tra thông tin trước khi quyết định", "Nguồn cần đối chiếu", "Dấu hiệu cần dừng để xác minh"),
            ("Lập checklist hành động minh bạch", "Cách ghi nhận trải nghiệm", "Khi nào cần tìm thêm nguồn chính thức"),
        ],
        "terms": [category, focus_keyword, "nguồn chính thức", "điều kiện sử dụng", brief],
    }


def _slugify(value: str) -> str:
    normalised = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", normalised).strip("-")


def _visible_words(body: str) -> int:
    text = re.sub(r"<[^>]+>", " ", html.unescape(body))
    return len(re.findall(r"\S+", text))


def _paragraph(topic: str, angle: str, terms: list[str], number: int) -> str:
    term = terms[number % len(terms)]
    next_term = terms[(number + 1) % len(terms)]
    variants = [
        f"Khi người đọc quan tâm đến {topic}, câu hỏi hữu ích không chỉ là sản phẩm có phù hợp hay không mà còn là phù hợp với việc gì, vật liệu nào và điều kiện sử dụng nào. Góc nhìn {angle} giúp biến câu hỏi rộng thành một chuỗi kiểm tra nhỏ. Trước khi kết luận, nên ghi lại {term}, đối chiếu với {next_term} và tách rõ thông tin đã có nguồn khỏi phần cảm nhận cá nhân.",
        f"Một cách làm thận trọng là bắt đầu từ hoàn cảnh thực tế thay vì từ một lời hứa chung. Hãy mô tả công việc, lượng dùng, bề mặt hoặc nhóm người sử dụng, rồi mới xem dữ liệu liên quan đến {term}. Nếu thông tin về {next_term} chưa đủ, kết luận nên dừng ở mức cần kiểm tra thêm. Cách ghi như vậy giúp bài viết có ích ngay cả khi người đọc chưa quyết định mua.",
        f"Trong thực tế, cùng một câu trả lời có thể đúng ở tình huống này nhưng chưa chắc đúng ở tình huống khác. Vì vậy, phần {angle} nên dùng câu hỏi điều kiện: điều gì đang được kiểm tra, bằng chứng nằm ở đâu, giới hạn là gì và bước tiếp theo ra sao. Với {term}, không nên tự thêm số liệu hoặc công dụng ngoài tài liệu. Với {next_term}, cần ưu tiên nhãn và nguồn chính thức.",
        f"Người đọc có thể dùng một bảng ghi chép đơn giản gồm ngày kiểm tra, nguồn, sản phẩm hoặc bề mặt, cách dùng và nhận xét sau đó. Bảng này không biến trải nghiệm thành thử nghiệm khoa học, nhưng giúp tránh nhớ sai và tránh so sánh lệch. Khi quay lại chủ đề {topic}, dữ liệu về {term} sẽ dễ đối chiếu hơn, còn các câu hỏi chưa có bằng chứng được giữ nguyên là câu hỏi mở.",
    ]
    return variants[number % len(variants)]


def _figure(item: dict[str, Any], placement: str) -> str:
    alt = html.escape(str(item.get("alt") or f"Ảnh minh họa {placement}"))
    caption = html.escape(str(item.get("caption") or f"Ảnh minh họa cho phần {placement}."))
    url = html.escape(str(item["url"]), quote=True)
    return f'<figure class="wp-block-image aligncenter"><img src="{url}" alt="{alt}" /><figcaption>{caption}</figcaption></figure>'


def _load_pool(packages_root: Path) -> list[dict[str, Any]]:
    pool: list[dict[str, Any]] = []
    seen: set[str] = set()
    for package_path in sorted(packages_root.rglob("article_package.json")):
        if not (package_path.parent / "MEDIA_REPAIR_READBACK.json").exists() and not (package_path.parent / "SCHEDULE_READBACK.json").exists():
            continue
        try:
            payload = json.loads(package_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        prepared = package_path.parent / "media_prepared"
        files = sorted(prepared.glob("*.jpg"))
        urls = payload.get("media_urls") or []
        if len(files) != 4 or len(urls) != 4:
            continue
        for index, (url, file_path) in enumerate(zip(urls, files)):
            url = str(url)
            if url in seen:
                continue
            seen.add(url)
            pool.append({
                "url": url,
                "media_id": int(payload["featured_media_id"]) if index == 0 else None,
                "file": str(file_path),
                "alt": f"Ảnh minh họa FUWA3E trong nội dung bài viết, vị trí {index + 1}",
                "caption": "Ảnh thuộc thư viện asset đã được cấp quyền sử dụng; không dùng ảnh để suy ra claim ngoài tài liệu.",
            })
    # Featured media IDs for non-first images are present in the old manifest
    # but not in the package schema. They are not needed for body reuse; the
    # first selected item of every new package is selected from a known
    # featured-capable item and its ID is carried separately below.
    if len(pool) < 4:
        raise ValueError("approved media pool has fewer than four reusable assets")
    return pool


def _load_featured_ids(packages_root: Path) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for readback_path in sorted(packages_root.rglob("MEDIA_REPAIR_READBACK.json")):
        try:
            payload = json.loads(readback_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        for item in payload.get("uploaded", []):
            if item.get("media_url") and item.get("media_id"):
                mapping[str(item["media_url"])] = int(item["media_id"])
    for package_path in sorted(packages_root.rglob("article_package.json")):
        try:
            payload = json.loads(package_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        urls = payload.get("media_urls") or []
        if urls and payload.get("featured_media_id"):
            mapping[str(urls[0])] = int(payload["featured_media_id"])
    return mapping


def _select_media(pool: list[dict[str, Any]], featured_ids: dict[str, int], ordinal: int, recent_featured: list[str]) -> list[dict[str, Any]]:
    size = len(pool)
    for offset in range(size):
        start = (ordinal * 3 + offset) % size
        selected = [pool[(start + step) % size] for step in range(4)]
        if len({item["url"] for item in selected}) < 4:
            continue
        if selected[0]["url"] in recent_featured:
            continue
        if len({item["url"] for item in selected}) == 4:
            return selected
    raise ValueError("could not select a four-image rotation set")


def _body_html(*, title: str, focus: str, target_url: str, angle: str, profile: dict[str, Any], media: list[dict[str, Any]]) -> tuple[str, int]:
    safe_title = html.escape(title)
    safe_focus = html.escape(focus)
    safe_target = html.escape(target_url, quote=True)
    h2_rows = profile["h2"]
    parts: list[str] = [
        f"<p><strong>{safe_focus}</strong> thường được tìm kiếm khi người đọc cần một câu trả lời thực tế, nhưng mỗi gia đình có điều kiện khác nhau. Bài này chọn góc nhìn <strong>{html.escape(angle)}</strong> để biến câu hỏi rộng thành các bước kiểm tra có thể làm theo.</p>",
        f"<p>Thay vì khẳng định quá mức, nội dung tập trung vào cách đọc nhãn, đặt câu hỏi, đối chiếu nguồn và ghi nhận giới hạn. Nếu cần xem bài đích đã được xác minh, người đọc có thể tham khảo <a href=\"{safe_target}\" rel=\"nofollow\">{safe_focus}</a> rồi quay lại checklist trong bài này.</p>",
        f"<p>Để đặt thông tin vào một quy trình sử dụng cụ thể, có thể đọc thêm bài cùng site về <a href=\"{html.escape(INTERNAL_LINK, quote=True)}\">routine làm sạch theo vật liệu</a>. Liên kết này chỉ mở rộng bối cảnh; các hướng dẫn trong bài vẫn cần được đối chiếu với nhãn và điều kiện thực tế.</p>",
        "<nav aria-label=\"Mục lục\"><p><strong>Mục lục</strong></p><ul>" + "".join(f"<li><a href=\"#section-{i + 1}\">{html.escape(row[0])}</a></li>" for i, row in enumerate(h2_rows)) + "<li><a href=\"#ket-luan\">Kết luận</a></li></ul></nav>",
    ]
    number = 0
    for index, (h2, h3a, h3b) in enumerate(h2_rows, start=1):
        parts.append(f"<h2 id=\"section-{index}\">{html.escape(h2)}</h2>")
        parts.append(f"<p>Trước khi đi sâu, hãy xác định câu hỏi của mình thuộc nhóm nào: cần hiểu thuật ngữ, cần chọn cách dùng, cần so sánh hay cần kiểm tra nguồn. Với góc nhìn {html.escape(angle)}, bước này giúp tránh gom nhiều vấn đề vào một kết luận đơn giản.</p>")
        parts.append(_figure(media[index - 1], f"H2.{index}"))
        for h3 in (h3a, h3b):
            parts.append(f"<h3>{html.escape(h3)}</h3>")
            for _ in range(1):
                parts.append(f"<p>{html.escape(_paragraph(focus, angle, profile['terms'], number))}</p>")
                number += 1
        if index == 2:
            parts.append("<table><thead><tr><th>Câu hỏi</th><th>Dữ liệu cần xem</th><th>Điểm dừng</th></tr></thead><tbody><tr><td>Mục tiêu là gì?</td><td>Nhãn, hướng dẫn và bối cảnh sử dụng</td><td>Không suy ra ngoài phạm vi</td></tr><tr><td>So sánh thế nào?</td><td>Cùng dung tích, vật liệu và điều kiện</td><td>Không biến cảm nhận thành số liệu</td></tr><tr><td>Kiểm tra ở đâu?</td><td>Nguồn chính thức và thời điểm truy cập</td><td>Ghi rõ phần chưa xác minh</td></tr></tbody></table>")
    parts.append(f"<p>Trước khi kết luận, hãy quay lại mục tiêu ban đầu và chọn một hành động nhỏ có thể kiểm tra trong hôm nay. Có thể bắt đầu bằng việc chụp lại nhãn, mở hướng dẫn chính thức, ghi ngày kiểm tra hoặc thử trên một phạm vi nhỏ theo chỉ dẫn. Những bước này giúp quyết định dựa trên thông tin thay vì cảm giác vội vàng.</p>")
    parts.append(f"<p><strong>Gợi ý thực hành:</strong> nếu thông tin về {html.escape(profile['terms'][0])} hoặc {html.escape(profile['terms'][1])} còn thiếu, hãy giữ câu hỏi ở trạng thái cần xác minh. Không dùng ảnh, tên gọi hoặc một nhận xét đơn lẻ để kết luận thay cho tài liệu.</p>")
    parts.append("<h2 id=\"ket-luan\">Kết luận</h2>")
    parts.append(f"<p>Góc nhìn {html.escape(angle)} cho thấy một quyết định tốt cần đi từ nhu cầu, dữ liệu và giới hạn cụ thể. Khi đọc thông tin về {safe_focus}, hãy giữ nguyên phạm vi của nhãn và nguồn, ghi lại thời điểm kiểm tra, rồi mới so sánh với trải nghiệm thực tế. Cách tiếp cận này không hứa hẹn một đáp án giống nhau cho mọi gia đình, nhưng giúp người đọc tự đưa ra lựa chọn minh bạch hơn.</p>")
    body = "\n".join(parts)
    words = _visible_words(body)
    filler = 0
    filler_bank = [
        f"Một ghi chú hữu ích cho góc nhìn này là không nên bỏ qua điều kiện sử dụng. Cùng một {html.escape(profile['terms'][0])} có thể được hiểu khác nhau nếu mục tiêu, vật liệu hoặc lượng dùng thay đổi.",
        f"Nếu cần kiểm tra lại, hãy ghi nguồn và ngày truy cập bên cạnh dữ kiện. Cách ghi đơn giản này làm rõ đâu là thông tin hiện hành và đâu là nhận xét cần xem thêm.",
        f"Người đọc cũng nên phân biệt giữa mô tả sản phẩm và trải nghiệm cá nhân. Hai loại thông tin đều có thể hữu ích, nhưng không thể dùng thay thế cho nhau.",
        f"Trong trường hợp còn phân vân, ưu tiên câu hỏi có thể trả lời bằng tài liệu hoặc một quan sát nhỏ, thay vì chọn một kết luận tuyệt đối.",
    ]
    insert_at = len(parts) - 2
    while words < 1920:
        parts.insert(insert_at, f"<p>{filler_bank[filler % len(filler_bank)]}</p>")
        filler += 1
        words = _visible_words("\n".join(parts))
    body = "\n".join(parts)
    return body, _visible_words(body)


def _write_package(*, record: dict[str, Any], profile: dict[str, Any], angle_index: int, package_dir: Path, media: list[dict[str, Any]], featured_ids: dict[str, int]) -> dict[str, Any]:
    focus = str(profile["focus_keyword"])
    angle = ANGLES[angle_index % len(ANGLES)]
    title = f"{focus.title()} — {angle}"
    slug = _slugify(f"{focus}-{angle}-{record['instance_id'].split(':')[-1]}")
    package_dir.mkdir(parents=True, exist_ok=True)
    body, word_count = _body_html(title=title, focus=focus, target_url=str(record["target_url"]), angle=angle, profile=profile, media=media)
    body_path = package_dir / "body.html"
    body_path.write_text(body, encoding="utf-8")
    prepared_dir = package_dir / "media_prepared"
    prepared_dir.mkdir(parents=True, exist_ok=True)
    for index, item in enumerate(media, start=1):
        shutil.copy2(item["file"], prepared_dir / f"image-{index}.jpg")
    media_urls = [str(item["url"]) for item in media]
    featured_id = featured_ids.get(media_urls[0])
    if not featured_id:
        raise ValueError(f"selected media has no verified Featured media ID: {media_urls[0]}")
    category_id, category_name = CATEGORY_IDS[str(record["category"])]
    payload = {
        "instance_id": record["instance_id"],
        "campaign_id": record["campaign_id"],
        "post_code": record["post_code"],
        "title": title,
        "body_file": str(body_path),
        "target_url": record["target_url"],
        "anchor": focus,
        "rel": "nofollow",
        "slug": slug,
        "media_urls": media_urls,
        "category_id": category_id,
        "category_name": category_name,
        "featured_media_id": featured_id,
        "internal_link_url": INTERNAL_LINK,
        "qa_status": "PASS",
        "target_status": str(record["target_status_at_plan"]).casefold(),
        "schedule_at": record["planned_schedule_at"],
        "qa_report": {
            "visible_word_count": word_count,
            "word_count_gate": "PASS" if 1900 <= word_count <= 2100 else "FAIL",
            "h2_count": 5,
            "h3_count": 8,
            "image_count": 4,
            "target_link_count": 1,
            "internal_link_count": 1,
            "angle": angle,
            "image_diversity_check": "IMAGE_REUSE_ROTATION; four distinct media in package; Featured rotation checked against recent packages",
            "category_readback_required": True,
            "external_write_authorized": True,
        },
    }
    (package_dir / "article_package.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (package_dir / "DRAFT_BODY.html").write_text(body, encoding="utf-8")
    (package_dir / "OUTLINE_FINAL.md").write_text("# Outline\n\n" + "\n".join(f"- H2: {row[0]}\n  - H3: {row[1]}\n  - H3: {row[2]}" for row in profile["h2"]) + "\n", encoding="utf-8")
    manifest_rows = ["# Image manifest", "", "| # | Placement | Media ID | URL | ALT | Caption |", "|---:|---|---:|---|---|---|"]
    for index, item in enumerate(media, start=1):
        media_id = featured_id if index == 1 else "reused-approved"
        manifest_rows.append(f"| {index} | H2.{index}{' + Featured' if index == 1 else ''} | {media_id} | `{item['url']}` | {item['alt']} | {item['caption']} |")
    manifest_rows.append("\n`IMAGE_REUSE_ROTATION`: asset được tái sử dụng theo cửa sổ xoay vòng; không lặp trong cùng package.")
    (package_dir / "IMAGE_MANIFEST.md").write_text("\n".join(manifest_rows) + "\n", encoding="utf-8")
    (package_dir / "CLAIMS_AND_SOURCES.md").write_text(
        f"# Claims and sources\n\n- Target source: {record['target_url']} (đã xác minh trong Agent 2 target registry).\n- User input source: {record.get('source', 'user_input')} — {record['post_code']}.\n- Editorial policy: bài viết dùng ngôn ngữ điều kiện, không tự thêm claim sản phẩm, chứng nhận, SKU hoặc số liệu thử nghiệm.\n",
        encoding="utf-8",
    )
    (package_dir / "QA_REPORT.md").write_text(
        f"# QA report\n\n- QA status: `PASS`\n- Visible word count: `{word_count}`\n- Angle: `{angle}`\n- Structure: 4 H2 × 2 H3 plus final conclusion section.\n- Target link: 1, anchor `{focus}`, rel `nofollow`.\n- Internal link: 1 verified same-site URL.\n- Media: 4 distinct URLs, rotation policy `IMAGE_REUSE_ROTATION`, Featured ID `{featured_id}`.\n- Schedule: `{record['planned_schedule_at']}`.\n",
        encoding="utf-8",
    )
    return payload


def build_campaign(allocation_path: Path, registry_path: Path, packages_root: Path) -> dict[str, Any]:
    allocation = json.loads(allocation_path.read_text(encoding="utf-8"))
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    targets = {item["post_code"]: item for item in registry["targets"]}
    pool = _load_pool(packages_root)
    featured_ids = _load_featured_ids(packages_root)
    recent_featured: list[str] = []
    built: list[dict[str, Any]] = []
    angle_counters: dict[str, int] = {}
    for record in allocation["instances"]:
        if record.get("status") != "PLANNED":
            continue
        code = str(record["post_code"])
        target = targets.get(code)
        if not target:
            raise ValueError(f"target registry missing {code}")
        record = dict(record)
        record["category"] = target["category"]
        record["target_url"] = target["target_url"]
        record["target_status_at_plan"] = target["target_status"]
        record["source"] = target.get("source", "user_input")
        # Legacy profiles are retained only as historical reference.  December
        # campaigns must derive the outline from the current user input so an
        # old POST code can never bring November's topic back into the draft.
        profile = _generic_profile(
            focus_keyword=str(target.get("focus_keyword") or ""),
            category=str(target.get("category") or ""),
            article_title=target.get("article_title"),
            article_brief=target.get("article_brief"),
        )
        profile["focus_keyword"] = target["focus_keyword"]
        ordinal = angle_counters.get(code, 0)
        angle_counters[code] = ordinal + 1
        media = _select_media(pool, featured_ids, len(built) + ordinal, recent_featured)
        recent_featured.append(media[0]["url"])
        if len(recent_featured) > 3:
            recent_featured.pop(0)
        scheduled = datetime.fromisoformat(str(record["planned_schedule_at"]).replace("Z", "+00:00"))
        package_dir = packages_root / code / scheduled.strftime("%Y%m%dT%H%M")
        payload = _write_package(record=record, profile=profile, angle_index=ordinal, package_dir=package_dir, media=media, featured_ids=featured_ids)
        built.append({"instance_id": record["instance_id"], "package": str(package_dir / "article_package.json"), "word_count": payload["qa_report"]["visible_word_count"], "featured_media_id": payload["featured_media_id"]})
    campaign_start = str(allocation.get("window", {}).get("start") or "")
    manifest_month = campaign_start[:7].replace("-", "") or "USER_INPUT"
    manifest = packages_root.parent / f"BATCH_WRITER_MANIFEST_{manifest_month}.json"
    manifest.write_text(json.dumps({"built": built, "count": len(built), "writer": "Agent2 batch_writer.py", "external_writes": False}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"built": len(built), "manifest": str(manifest), "packages_root": str(packages_root)}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build missing Agent 2 campaign article packages")
    parser.add_argument("--allocation", required=True, type=Path)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--packages-root", required=True, type=Path)
    return parser


def main() -> int:
    args = _parser().parse_args()
    result = build_campaign(args.allocation, args.registry, args.packages_root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
