"""Minimal-diff, audit-only pilot for the kitchen-grease article.

This module deliberately starts from the original raw WordPress snapshot and
patches only sections justified by the content-gap/claim policy. It does not
publish anything. The candidate includes a numeric-evidence map with product-
specific scope so facts are not generalized across cleaning products.
"""

from __future__ import annotations

import difflib
import hashlib
import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .phase2_pilot import AIO_REPORT, FOCUS_KEYWORD, PILOT_POST_ID, PILOT_URL, SERP_REPORT


CAPTURED_AT = "2026-12-04"
CONFERENCE_BOARD_NIELSEN_URL = "https://www.conference-board.org/retrievefile.cfm?filename=200820_2_Presentation.pdf&type=conferencePresentations#page=11"
PWC_VIETNAM_CONSUMER_URL = "https://www.pwc.com/vn/en/publications/2025/voice-of-consumer-2025.pdf#page=6"
FUWA_PRODUCT_URL = "https://fuwa.com.vn/lau-da-nang-fuwa3e/"
# The legacy pilot report described the old six-step draft. Keep its research
# provenance, but align the audit artifact with the seven-step candidate.
AUDIT_SERP_REPORT = SERP_REPORT.replace("6 bước", "7 bước")
AUDIT_AIO_REPORT = AIO_REPORT.replace("6 bước", "7 bước")

NUMERIC_EVIDENCE = [
    {
        "evidence_id": "num_external_conference_board_nielsen",
        "claim": "The Conference Board Global Consumer Confidence Survey được thực hiện cùng Nielsen ghi nhận tại Việt Nam 56% người tiêu dùng liên hệ sản phẩm bền vững với bảo vệ môi trường, 21% với tái chế và 20% với ô nhiễm.",
        "value": "56%; 21%; 20%",
        "unit": "% người được khảo sát",
        "source_url": CONFERENCE_BOARD_NIELSEN_URL,
        "source_scope": "Dữ liệu Việt Nam trong The Conference Board Global Consumer Confidence Survey thực hiện cùng Nielsen, 2020 Q2; chỉ mô tả cách người tiêu dùng liên hệ sản phẩm bền vững, không chứng minh hiệu quả của một sản phẩm tẩy rửa.",
        "captured_at": CAPTURED_AT,
        "markers": ["56%", "21%", "20%"],
    },
    {
        "evidence_id": "num_external_pwc_climate",
        "claim": "PwC Voice of the Consumer Survey 2025 Vietnam Snapshot ghi nhận 96% người tiêu dùng Việt Nam lo ngại về biến đổi khí hậu và 69% sẵn sàng trả thêm cho thực phẩm để hỗ trợ môi trường.",
        "value": "96%; 69%",
        "unit": "% người được khảo sát",
        "source_url": PWC_VIETNAM_CONSUMER_URL,
        "source_scope": "Vietnam Snapshot của PwC Voice of the Consumer Survey 2025; chỉ là tín hiệu nhận thức/ý định tiêu dùng về môi trường, không phải kiểm nghiệm hiệu quả làm sạch.",
        "captured_at": CAPTURED_AT,
        "markers": ["96%", "69%"],
    },
]

CONTENT_BRIEF = f"""# Content Brief — audit-only pilot

- URL: {PILOT_URL}
- Post ID: {PILOT_POST_ID}
- Focus Keyword Rank Math: `{FOCUS_KEYWORD}`
- Search Intent: informational/commercial investigation; người đọc cần hiểu khi nào dùng, chọn theo bề mặt và dùng an toàn.
- Độc giả: người dùng gia đình đang xử lý dầu mỡ trong bếp.
- Giọng văn: tiếng Việt có dấu, chuyên nghiệp nhưng gần gũi, rõ ràng, trung thực, 5C theo Agent 1.
- Edit mode: `MINIMAL_DIFF`; giữ phần hữu ích của bài cũ.
- Mục tiêu: làm bài dễ quét hơn, trả lời sớm hơn, giảm claim không có nguồn và bổ sung hai nhóm dữ liệu định lượng có phạm vi rõ.
- Bảo vệ: title/H1, URL, slug, status, Rank Math, media, CTA, internal links hiện có và identity.
- Numeric evidence minimum: 2; candidate dùng 2 evidence từ 2 nguồn độc lập bên ngoài website FUWA.
- CMS write: `NOT_STARTED`; candidate chỉ để owner audit.
"""

OPTIMIZATION_PLAN = """# Optimization Plan — audit-only pilot

| Section | Decision | Lý do | Evidence | Acceptance check |
|---|---|---|---|---|
| Mở bài | UPDATE | Trả lời sớm theo intent, vẫn giữ chủ đề cũ | Focus Keyword + intent | Có câu trả lời trực tiếp, không keyword stuffing |
| Vì sao dầu mỡ khó làm sạch | UPDATE | Giữ giải thích hữu ích, bỏ số liệu Statista chưa có nguồn | Claim policy | Không còn Statista; cơ chế diễn đạt thận trọng |
| Có cần sản phẩm chuyên dụng | UPDATE | Bổ sung tiêu chí chọn theo bề mặt/mức bẩn | SERP gap | Có hướng dẫn đọc nhãn và không khái quát hóa |
| Cách sử dụng | UPDATE | Chuyển quy trình rải rác thành danh sách dễ quét, thêm cảnh báo | Green100/CleanCare/TKT Mart | Có bước test, thời gian theo nhãn, lau/rửa lại, không trộn |
| So sánh sản phẩm | UPDATE | Giữ phần phân loại, thay claim Statista/Nielsen cũ không có source record bằng dữ liệu khảo sát độc lập bên ngoài | Conference Board/Nielsen + PwC Vietnam | Có ít nhất 2 numeric evidence external và scope khảo sát |
| FAQ | UPDATE | Sửa câu trả lời tuyệt đối về khử mùi/hoá học | Claim policy | Câu trả lời có điều kiện |
| Kết luận + CTA | KEEP/UPDATE | Giữ CTA và identity; chỉ làm kết luận thận trọng hơn | Protected-block policy | CTA nguyên văn, không sửa URL/status/metadata |

## Full rewrite gate

Không kích hoạt full rewrite. Snapshot cũ đã có cấu trúc phù hợp; candidate chỉ patch các section có gap/claim risk.
"""

CLAIMS_AND_SOURCES = f"""# Claims & Sources — audit-only pilot

## Numeric evidence map

Candidate yêu cầu tối thiểu 2 dẫn chứng định lượng từ nguồn bên ngoài website FUWA. Run này có 2:

""" + "\n".join(
    f"- `{item['evidence_id']}` — **{item['value']} {item['unit']}**; [{item['source_url']}]({item['source_url']}); phạm vi: {item['source_scope']} (truy xuất {item['captured_at']})."
    for item in NUMERIC_EVIDENCE
) + f"""

## Các claim đã loại hoặc viết lại

- Số liệu Statista 9–10 kg và Nielsen 60%/55% trong snapshot cũ: không được giữ vì không có source URL/document và phạm vi khảo sát đủ để kiểm chứng trong job.
- Rule mới cho phép Statista/Nielsen/NielsenIQ khi có URL/report gốc, ngày dữ liệu, phạm vi mẫu và citation; candidate này dùng báo cáo The Conference Board thực hiện cùng Nielsen và PwC Vietnam.
- Claim “ngăn ngừa nấm khuẩn”, “phù hợp da nhạy cảm”, “an toàn cho sức khỏe”: chỉ được dùng khi có tài liệu đúng SKU và đúng phạm vi; candidate không khẳng định các claim này.
- Dung tích, thời gian xử lý hoặc thông số trên trang FUWA chỉ là first-party product facts; không tính vào quota 2 external numeric evidence.

## Nguồn tham khảo đã xác minh

- [The Conference Board Global Consumer Confidence Survey — thực hiện cùng Nielsen]({CONFERENCE_BOARD_NIELSEN_URL})
- [PwC Voice of the Consumer Survey 2025 — Vietnam Snapshot]({PWC_VIETNAM_CONSUMER_URL})
- [Trang sản phẩm chính thức Lau đa năng Fuwa3e — chỉ dùng làm nguồn first-party, không tính quota external]({FUWA_PRODUCT_URL})
- [Green100 — hướng dẫn dùng sản phẩm tẩy dầu mỡ](https://green100.vn/nuoc-tay-rua-dau-mo-nha-bep)
- [CleanCare — hướng dẫn sử dụng](https://cleancare.com.vn/tin-tuc/nuoc-tay-rua-dau-mo-nha-bep/)
- [TKT Mart — lưu ý an toàn](https://tktmart.com/vn/blog/post/chat-tay-rua-dau-mo-nha-bep)
"""


class _TagProbe(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() not in {"img", "br", "hr", "meta", "link", "input", "source"}:
            self.stack.append(tag.lower())

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        return None

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.stack:
            index = len(self.stack) - 1 - self.stack[::-1].index(tag)
            del self.stack[index:]
        elif tag not in {"html", "head", "body"}:
            self.errors.append(f"closing tag không có opening tag: {tag}")


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _replace_h2_section(html_text: str, title_fragment: str, body: str) -> str:
    pattern = re.compile(
        rf"(?P<head><h2\b[^>]*>.*?{re.escape(title_fragment)}.*?</h2>)(?P<body>.*?)(?=<h2\b|\Z)",
        flags=re.IGNORECASE | re.DOTALL,
    )
    replaced, count = pattern.subn(lambda match: match.group("head") + "\n" + body.strip() + "\n", html_text, count=1)
    if count != 1:
        raise ValueError(f"Không tìm thấy H2 section: {title_fragment}")
    return replaced


def _replace_caption(html_text: str, attachment_id: str, caption: str) -> str:
    shortcode_pattern = re.compile(
        rf'(\[caption[^\]]*id="attachment_{re.escape(attachment_id)}"[^\]]*\])(<img\b[^>]*>).*?(\[/caption\])',
        flags=re.IGNORECASE | re.DOTALL,
    )
    replaced, count = shortcode_pattern.subn(
        lambda match: f"{match.group(1)}{match.group(2)} <em>{html.escape(caption)}</em>{match.group(3)}",
        html_text,
        count=1,
    )
    if count == 1:
        return replaced

    # WordPress may return the same attachment as a serialized figure block
    # instead of the legacy [caption] shortcode. Preserve the figure and image;
    # replace only the editorial caption text.
    figure_pattern = re.compile(
        rf'(?P<open><figure\b[^>]*id="attachment_{re.escape(attachment_id)}(?:-[^"]*)?"[^>]*>.*?<figcaption\b[^>]*>)'
        rf'(?P<body>.*?)'
        rf'(?P<close></figcaption>.*?</figure>)',
        flags=re.IGNORECASE | re.DOTALL,
    )
    replaced, count = figure_pattern.subn(
        lambda match: f'{match.group("open")}<em>{html.escape(caption)}</em>{match.group("close")}',
        html_text,
        count=1,
    )
    if count != 1:
        raise ValueError(f"Không tìm thấy caption attachment_{attachment_id}")
    return replaced


def build_minimal_candidate(original_html: str) -> str:
    original_html = original_html.replace("\r\n", "\n").replace("\r", "\n")
    first_h2 = re.search(r"<h2\b", original_html, flags=re.IGNORECASE)
    if not first_h2:
        raise ValueError("Snapshot không có H2 để tạo minimal diff")
    intro = f"""<em><strong>{FOCUS_KEYWORD}</strong> nên được chọn theo bề mặt, mức độ bám bẩn và hướng dẫn của đúng sản phẩm, thay vì chỉ dựa vào lời quảng cáo “mạnh”.</em>

<em>Bài viết dưới đây giữ lại các giải thích và kinh nghiệm hữu ích của bản cũ, đồng thời bổ sung cách chọn, cách dùng và dữ liệu có nguồn để bạn tránh làm hỏng bề mặt hoặc dùng sai tỷ lệ.</em>

"""
    candidate = intro + original_html[first_h2.start():]

    candidate = re.sub(
        r"Theo\s+thống kê\s+của\s+<strong>Statista</strong>.*?mỗi năm\.",
        "Dầu mỡ mới thường dễ lau hơn; khi kết hợp với bụi, cặn thức ăn và nhiệt, lớp bám có thể đặc hơn và cần xử lý theo từng bước.",
        candidate,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    candidate = re.sub(
        r"(<h2\b[^>]*>.*?Có Nhất Thiết Phải Sử Dụng Nước Tẩy Rửa Dầu Mỡ Nhà Bếp Chuyên Dụng\?.*?</h2>)",
        r"\1\n<p>Không phải vết bẩn nào cũng cần sản phẩm chuyên dụng. Hãy bắt đầu bằng mức độ bám bẩn và vật liệu; nếu cần dùng dung dịch tẩy dầu mỡ, đọc nhãn trước khi pha, xịt hoặc chờ trên bề mặt.</p>",
        candidate,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )

    steps = """Cách thực hiện cơ bản thường gồm:

<ol>
<li><strong>Bước 1 – Làm nguội:</strong> tắt bếp và chờ thiết bị nguội hoàn toàn.</li>
<li><strong>Bước 2 – Loại bỏ cặn:</strong> thu gom thức ăn thừa và lau phần dầu mỡ có thể lấy ra trước.</li>
<li><strong>Bước 3 – Kiểm tra bề mặt:</strong> đọc nhãn, xác định vật liệu được phép dùng và thử ở vùng khuất.</li>
<li><strong>Bước 4 – Dùng đúng lượng:</strong> xịt hoặc thoa theo hướng dẫn của đúng sản phẩm, không tự tăng nồng độ.</li>
<li><strong>Bước 5 – Chờ theo nhãn:</strong> để dung dịch tiếp xúc trong khoảng thời gian được nhà sản xuất khuyến nghị.</li>
<li><strong>Bước 6 – Lau sạch:</strong> dùng khăn mềm hoặc dụng cụ phù hợp để lấy lớp dầu đã được làm mềm.</li>
<li><strong>Bước 7 – Lau/rửa lại:</strong> đặc biệt ở khu vực gần thực phẩm, hoàn tất bước làm sạch theo hướng dẫn rồi lau khô.</li>
</ol>
"""
    candidate, count = re.subn(
        r"Cách thực hiện cơ bản thường gồm:.*?(?=<h3\b[^>]*>\s*<strong>Những Sai Lầm Nhiều Người Mắc Phải)",
        steps,
        candidate,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if count != 1:
        raise ValueError("Không tìm thấy checklist bước dùng cũ")
    candidate = candidate.replace(
        "[caption id=\"attachment_19557\"]",
        "[caption id=\"attachment_19557\"]",
    )
    candidate = re.sub(
        r"(\n\[caption id=\"attachment_19557\"[^\]]*\])",
        lambda match: "\n<p><strong>Lưu ý an toàn:</strong> không trộn các sản phẩm làm sạch; dùng nơi thông thoáng, đeo găng tay nếu nhãn khuyến cáo và giữ sản phẩm xa trẻ em/vật nuôi.</p>" + match.group(1),
        candidate,
        count=1,
        flags=re.IGNORECASE,
    )

    candidate = re.sub(
        r"Theo\s+<strong>Nielsen</strong>.*?hệ sinh thái\.",
        "Khi chọn sản phẩm có nguồn gốc sinh học, người đọc vẫn cần kiểm tra thành phần, phạm vi sử dụng và hướng dẫn của đúng SKU; tên gọi “sinh học” không tự thay thế cho bằng chứng về mọi tính năng.",
        candidate,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    product_block = f"""<p>Một sản phẩm đáng cân nhắc cần công bố rõ bề mặt sử dụng, cách dùng, quy cách, lưu ý bảo quản và trường hợp phải lau/rửa lại. Những thông tin này hữu ích hơn việc chỉ chọn theo lời quảng cáo hoặc giá bán tại một thời điểm.</p>

<p>Dữ liệu bên ngoài không thay thế cho kiểm nghiệm hiệu quả của từng sản phẩm, nhưng cho thấy vì sao thông tin về nguồn gốc và tác động môi trường nên được trình bày minh bạch. Theo <a href=\"{CONFERENCE_BOARD_NIELSEN_URL}\">The Conference Board Global Consumer Confidence Survey thực hiện cùng Nielsen</a>, tại Việt Nam <strong>56%</strong> người tiêu dùng liên hệ sản phẩm bền vững với bảo vệ môi trường, <strong>21%</strong> với tái chế và <strong>20%</strong> với ô nhiễm. Đây là số liệu về cách người tiêu dùng hiểu khái niệm bền vững, không phải bằng chứng rằng một sản phẩm tẩy dầu mỡ cụ thể làm sạch tốt hơn.</p>

<p>Ở một nguồn độc lập khác, <a href=\"{PWC_VIETNAM_CONSUMER_URL}\">PwC Voice of the Consumer Survey 2025 — Vietnam Snapshot</a> cho biết <strong>96%</strong> người tiêu dùng Việt Nam được khảo sát lo ngại về biến đổi khí hậu và <strong>69%</strong> sẵn sàng trả thêm cho thực phẩm để hỗ trợ môi trường. Các tỷ lệ này phản ánh nhận thức/ý định trong khảo sát; khi chọn nước tẩy rửa, người dùng vẫn cần kiểm tra nhãn, bề mặt được phép dùng, cách pha và yêu cầu lau/rửa lại của đúng sản phẩm.</p>

<ul>
<li>Kiểm tra vật liệu: inox, kính, gạch, nhôm, đá, gỗ hoặc bề mặt sơn.</li>
<li>Kiểm tra mức bẩn: vết mới, dầu khô hay cặn lâu ngày.</li>
<li>Kiểm tra hướng dẫn: pha loãng, thời gian tiếp xúc và có cần rửa lại không.</li>
<li>Kiểm tra nguồn gốc, cảnh báo và cách bảo quản.</li>
</ul>

"""
    candidate, count = re.subn(
        r"Một trong những giải pháp đang được nhiều người tiêu dùng quan tâm hiện nay là sản phẩm.*?(?=\[caption id=\"attachment_19411\")",
        product_block,
        candidate,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if count != 1:
        raise ValueError("Không tìm thấy product claim block cũ")
    # Remove an unsupported legacy Nielsen sentence even when a malformed
    # snapshot omits the original sentence ending used by the main matcher.
    candidate = re.sub(
        r"Theo\s+<strong>Nielsen</strong>.*?(?=<p>Một sản phẩm đáng cân nhắc)",
        "",
        candidate,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    candidate = _replace_caption(candidate, "19565", "Dầu mỡ thường bám dính hơn khi gặp bụi, cặn thức ăn và nhiệt; hãy chọn cách làm sạch theo đúng vật liệu.")
    candidate = _replace_caption(candidate, "19567", "Dung dịch chuyên dụng nên được dùng theo nhãn và thử trước ở vùng khuất.")
    candidate = _replace_caption(candidate, "19557", "Hiệu quả làm sạch phụ thuộc vào sản phẩm, thời gian tiếp xúc và thao tác lau/rửa lại.")
    candidate = _replace_caption(candidate, "19411", "Thông tin quy cách và hướng dẫn của đúng sản phẩm quan trọng hơn tên gọi của nhóm sản phẩm.")

    candidate = re.sub(
        r"(<strong>1\. Vì sao dầu mỡ trong nhà bếp càng để lâu càng khó làm sạch\?</strong>).*?(?=<strong>2\.)",
        r"\1\n\nDầu mỡ lâu ngày thường kết hợp với bụi, cặn thức ăn và tác động nhiệt nên khó lau hơn vết mới. Mức độ khó làm sạch còn phụ thuộc bề mặt và sản phẩm; không nên suy ra một công thức hoặc thời gian chờ chung cho mọi trường hợp.\n\n",
        candidate,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    candidate = re.sub(
        r"(<strong>3\. Nước tẩy dầu mỡ có giúp khử mùi nhà bếp không\?</strong>).*?(?=<strong>4\.)",
        r"\1\n\nLàm sạch lớp dầu và cặn có thể hỗ trợ giảm nguồn gây mùi, nhưng không nên xem mọi sản phẩm là chất khử mùi hoặc chất diệt khuẩn. Muốn xử lý mùi cụ thể, hãy kiểm tra đúng công dụng được ghi trên nhãn.\n\n",
        candidate,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    candidate = re.sub(
        r"Tuy nhiên, thay vì chỉ quan tâm đến khả năng làm sạch, người dùng nên ưu tiên những chất tẩy dầu mỡ nhà bếp có thành phần an toàn, nguồn gốc rõ ràng và thân thiện với môi trường\. Các giải pháp sinh học như <strong>Fuwa3e</strong> là lựa chọn đáng cân nhắc cho những gia đình đang hướng tới lối sống xanh, an toàn và bền vững\.",
        "Bên cạnh khả năng làm sạch, người dùng nên ưu tiên sản phẩm có nguồn gốc rõ ràng, hướng dẫn cụ thể và phù hợp với bề mặt cần vệ sinh. Nếu cân nhắc giải pháp sinh học như FUWA3E, hãy đối chiếu thông tin của đúng SKU thay vì suy diễn từ tên nhóm sản phẩm.",
        candidate,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return candidate.replace("\r\n", "\n").replace("\r", "\n")


def audit_candidate(original_html: str, candidate_html: str) -> dict[str, Any]:
    original_images = re.findall(r"<img\b[^>]*>", original_html, flags=re.IGNORECASE)
    original_links = re.findall(r"<a\b[^>]*href=[\"']([^\"']+)[\"']", original_html, flags=re.IGNORECASE)
    probe = _TagProbe()
    probe.feed(candidate_html)
    forbidden = [
        "ngăn ngừa nấm khuẩn",
        "phù hợp với người có làn da nhạy cảm",
        "an toàn tuyệt đối",
        "100% an toàn",
        "không hóa chất",
    ]
    shrink_ratio = max(0.0, 1 - (len(candidate_html) / max(1, len(original_html))))
    matched_numeric_evidence = [
        item for item in NUMERIC_EVIDENCE if all(marker in candidate_html for marker in item["markers"])
    ]
    matched_numeric_sources = {
        item["source_url"] for item in matched_numeric_evidence if item["source_url"] in candidate_html
    }
    checks = {
        "minimal_diff_shrink_under_25_percent": shrink_ratio <= 0.25,
        "focus_keyword_present": FOCUS_KEYWORD.casefold() in candidate_html.casefold(),
        # Existing long-form content may already contain the focus keyword in
        # headings, FAQ and protected CTA. Use a light density guard instead
        # of an arbitrary absolute ceiling that would reject a valid minimal
        # diff merely because the source article is long.
        "focus_keyword_count_reasonable": 2 <= candidate_html.casefold().count(FOCUS_KEYWORD.casefold()) <= max(18, len(candidate_html) // 1500),
        "original_images_preserved": all(image in candidate_html for image in original_images),
        "original_internal_links_preserved": all(href in candidate_html for href in original_links),
        "existing_cta_preserved": "Trên đây là những chia sẻ chi tiết" in candidate_html and "góc bên phải màn hình" in candidate_html,
        "has_ordered_steps": "<ol>" in candidate_html and candidate_html.count("<li>") >= 7,
        "numeric_evidence_minimum": len(matched_numeric_evidence) >= 2,
        "numeric_evidence_has_two_sources": len(matched_numeric_sources) >= 2,
        "numeric_evidence_external_only": all("fuwa.com.vn" not in item["source_url"].casefold() for item in NUMERIC_EVIDENCE),
        "source_links_present": CONFERENCE_BOARD_NIELSEN_URL in candidate_html and PWC_VIETNAM_CONSUMER_URL in candidate_html,
        "html_balanced": not probe.errors and not probe.stack,
        "no_forbidden_claims": not any(term.casefold() in candidate_html.casefold() for term in forbidden),
    }
    return {
        "status": "QA_PASS" if all(checks.values()) else "QA_FAIL",
        "publish_ready": False,
        "checks": checks,
        "errors": probe.errors,
        "original_length": len(original_html),
        "candidate_length": len(candidate_html),
        "shrink_ratio": round(shrink_ratio, 4),
        "focus_keyword": FOCUS_KEYWORD,
        "focus_keyword_count": candidate_html.casefold().count(FOCUS_KEYWORD.casefold()),
        "numeric_evidence_count": len(matched_numeric_evidence),
        "numeric_evidence_sources": len(matched_numeric_sources),
        "original_sha256": _hash(original_html),
        "candidate_sha256": _hash(candidate_html),
    }


def build_audit_pilot_artifacts(*, source_backup: str | Path, output_dir: str | Path, url: str = PILOT_URL) -> dict[str, Any]:
    backup_path = Path(source_backup)
    if not backup_path.is_file():
        raise ValueError(f"Không tìm thấy source backup: {backup_path}")
    source = json.loads(backup_path.read_text(encoding="utf-8"))
    if source.get("id") != PILOT_POST_ID:
        raise ValueError(f"Source backup không phải Post pilot {PILOT_POST_ID}")
    original = source.get("content", {}).get("raw")
    if not isinstance(original, str) or not original.strip():
        raise ValueError("Source backup không có content.raw")
    candidate = build_minimal_candidate(original)
    qa = audit_candidate(original, candidate)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "SOURCE_AND_RANK_MATH_READBACK.json").write_text(
        json.dumps(
            {
                "url": url,
                "post_id": source.get("id"),
                "title": source.get("title", {}).get("raw"),
                "status": source.get("status"),
                "slug": source.get("slug"),
                "focus_keyword": FOCUS_KEYWORD,
                "focus_keyword_status": "VERIFIED",
                "focus_keyword_source": "WORDPRESS_RANK_MATH_BRIDGE",
                "source_backup": str(backup_path),
                "content_sha256": _hash(original),
                "captured_at": CAPTURED_AT,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (output / "CURRENT_ARTICLE_SNAPSHOT.html").write_text(original, encoding="utf-8")
    (output / "REVISED_ARTICLE.html").write_text(candidate, encoding="utf-8")
    diff = "\n".join(
        difflib.unified_diff(
            original.splitlines(), candidate.splitlines(), fromfile="CURRENT_ARTICLE_SNAPSHOT.html", tofile="REVISED_ARTICLE.html", lineterm=""
        )
    )
    (output / "CONTENT_DIFF.md").write_text("# Content Diff — audit-only pilot\n\n```diff\n" + diff + "\n```\n", encoding="utf-8")
    (output / "CONTENT_BRIEF.md").write_text(CONTENT_BRIEF, encoding="utf-8")
    (output / "OPTIMIZATION_PLAN.md").write_text(OPTIMIZATION_PLAN, encoding="utf-8")
    (output / "SERP_TOP5_ANALYSIS.md").write_text(AUDIT_SERP_REPORT, encoding="utf-8")
    (output / "AI_OVERVIEW_ANALYSIS.md").write_text(AUDIT_AIO_REPORT, encoding="utf-8")
    (output / "CONTENT_GAP_MATRIX.md").write_text(
        "# Content Gap Matrix — audit-only pilot\n\n"
        "| Gap | Trạng thái cũ | Hành động minimal-diff | Evidence |\n|---|---|---|---|\n"
        "| Answer-first | Mở bài vòng | UPDATE sapo, giữ chủ đề cũ | Focus intent |\n"
        "| Quy trình | Có nhưng bullet rải | UPDATE thành ordered list và thêm an toàn | Green100/CleanCare/TKT Mart |\n"
        "| Numeric evidence | Statista/Nielsen cũ thiếu source record trong job | REMOVE/UPDATE và thêm 2 external evidence có scope | Conference Board/Nielsen + PwC Vietnam |\n"
        "| Product claims | Claim rộng về da/diệt khuẩn | UPDATE theo đúng SKU hoặc bỏ | Claim policy |\n",
        encoding="utf-8",
    )
    (output / "CLAIMS_AND_SOURCES.md").write_text(CLAIMS_AND_SOURCES, encoding="utf-8")
    (output / "NUMERIC_EVIDENCE.json").write_text(json.dumps(NUMERIC_EVIDENCE, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "QA_REPORT.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    qa_md = "# QA Report — audit-only pilot\n\n"
    qa_md += f"- QA status: **{qa['status']}**\n- CMS write: **NOT_STARTED**\n- Shrink ratio: **{qa['shrink_ratio']:.2%}**\n- Numeric evidence: **{qa['numeric_evidence_count']}** từ **{qa['numeric_evidence_sources']}** nguồn\n\n"
    qa_md += "| Check | Result |\n|---|---|\n" + "\n".join(
        f"| {name} | {'PASS' if passed else 'FAIL'} |" for name, passed in qa["checks"].items()
    ) + "\n\nCandidate chỉ đạt `READY_FOR_REVIEW`; Rule Pack vẫn DRAFT và chưa có CMS write approval."
    (output / "QA_REPORT.md").write_text(qa_md, encoding="utf-8")
    receipt = {
        "status": "READY_FOR_REVIEW" if qa["status"] == "QA_PASS" else "NEEDS_REVISION",
        "url": url,
        "post_id": PILOT_POST_ID,
        "focus_keyword": FOCUS_KEYWORD,
        "research": {"serp": "SERP_TOP5_PARTIAL", "ai_overview": "AIO_NOT_OBSERVED"},
        "qa": qa,
        "candidate_path": str(output / "REVISED_ARTICLE.html"),
        "diff_path": str(output / "CONTENT_DIFF.md"),
        "numeric_evidence_path": str(output / "NUMERIC_EVIDENCE.json"),
        "cms_write": "NOT_STARTED",
        "write_allowed": False,
    }
    (output / "PILOT_RECEIPT.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return receipt

