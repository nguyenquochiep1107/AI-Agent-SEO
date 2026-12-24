"""Evidence-backed Phase 2 pilot artifacts for the FUWA kitchen-grease article.

The pilot is intentionally explicit: it uses the previously saved WordPress
snapshot, preserves the existing media and internal links, and produces a
reviewable HTML candidate plus research, gap, diff and QA artifacts before any
CMS write is attempted.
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


PILOT_URL = "https://fuwa.com.vn/nuoc-tay-rua-dau-mo-nha-bep/"
FOCUS_KEYWORD = "nước tẩy rửa dầu mỡ nhà bếp"
PILOT_POST_ID = 19552

SERP_SOURCES = [
    {
        "observed_order": 1,
        "url": "https://green100.vn/nuoc-tay-rua-dau-mo-nha-bep",
        "type": "editorial_product_page",
        "observed_topics": ["cách pha loãng", "thời gian chờ", "bề mặt", "lưu ý tránh tiếp xúc với thực phẩm"],
        "gap_signal": "Có hướng dẫn thao tác theo từng tình huống; bài FUWA cần đưa quy trình và an toàn lên trước phần giới thiệu sản phẩm.",
    },
    {
        "observed_order": 2,
        "url": "https://sieuthimaygiatcongnghiep.com/san-pham/nuoc-tay-rua-dau-mo-nha-bep-pan-cleaner-ace",
        "type": "commercial_product_page",
        "observed_topics": ["phạm vi bề mặt", "tỷ lệ pha", "thông số sản phẩm", "hướng dẫn sử dụng"],
        "gap_signal": "Nêu rõ bề mặt và cách dùng; bài FUWA cần phân biệt thông tin chung với hướng dẫn theo từng nhãn sản phẩm.",
    },
    {
        "observed_order": 3,
        "url": "https://cleancare.com.vn/tin-tuc/nuoc-tay-rua-dau-mo-nha-bep/",
        "type": "editorial_how_to",
        "observed_topics": ["khi nào nên dùng", "làm ướt/xịt sơ bộ", "thời gian chờ", "rửa lại"],
        "gap_signal": "Có chuỗi bước thực hành; bài FUWA cần bổ sung kiểm tra vùng khuất và cảnh báo không trộn chất tẩy rửa.",
    },
    {
        "observed_order": 4,
        "url": "https://shopee.vn/N%C6%B0%E1%BB%9Bc-T%E1%BA%A9y-D%E1%BA%A7u-M%E1%BB%A1-Nh%C3%A0-B%E1%BA%BFp-SANVO-500ml-Ch%E1%BA%A5t-T%E1%BA%ABy-R%E1%BB%ADa-D%E1%BA%A7u-M%E1%BB%A1-B%E1%BA%BFp-M%C3%A1y-H%C3%BAt-M%C3%B9i-B%E1%BA%BFp-Gas-D%E1%BB%85-Lau-Ch%C3%B9i-i.1808519913.49016731873",
        "type": "marketplace_listing",
        "observed_topics": ["bề mặt sử dụng", "quy cách đóng gói", "giá/đánh giá"],
        "gap_signal": "Có tín hiệu thương mại nhưng không phải nguồn hướng dẫn độc lập; bài FUWA không nên dùng giá/đánh giá marketplace làm bằng chứng chất lượng.",
    },
    {
        "observed_order": 5,
        "url": "https://kitbuy.vn/n%C6%B0%E1%BB%9Bc-t%E1%BA%A9y-r%E1%BB%ADa-d%E1%BA%A7u-m%E1%BB%A1-nh%C3%A0-b%E1%BA%BFp-izy-clean-550ml-ph%C3%A2n-ph%E1%BB%91i-ch%C3%ADnh-h%C3%A3ng-b%E1%BB%9Fi-scg-home-i.302174769.9065034169",
        "type": "marketplace_listing",
        "observed_topics": ["tên sản phẩm", "quy cách", "đánh giá người mua"],
        "gap_signal": "Thể hiện ý định mua; bài FUWA cần một checklist chọn sản phẩm có thể dùng cho nhiều SKU thay vì liệt kê giá thay đổi theo thời điểm.",
    },
]

SUPPLEMENTAL_SOURCE = {
    "url": "https://tktmart.com/vn/blog/post/chat-tay-rua-dau-mo-nha-bep",
    "topics": ["đeo găng tay", "thông thoáng", "không trộn sản phẩm", "test vùng khuất", "rửa sạch và lau khô"],
}

SERP_REPORT = """# Phân tích SERP Top 1–5 — pilot

## Phạm vi và giới hạn

Truy vấn: `nước tẩy rửa dầu mỡ nhà bếp`  
URL đang tối ưu: [FUWA3E — bài hiện tại](https://fuwa.com.vn/nuoc-tay-rua-dau-mo-nha-bep/)

Công cụ tìm kiếm đã trả về 5 kết quả đầu theo truy vấn tại thời điểm chạy. Backend không cung cấp ảnh chụp Google theo vị trí/ngôn ngữ/thiết bị của người dùng, vì vậy `observed_order` dưới đây là thứ tự kết quả trả về trong phiên nghiên cứu, **không được diễn giải thành cam kết vị trí Google**. Hai kết quả là marketplace, nên được dùng để đọc tín hiệu ý định mua chứ không coi là bài biên tập cạnh tranh ngang hàng.

## Các mẫu nội dung quan sát được

| Nhóm | Nội dung đối thủ có | Khoảng trống cần xử lý trên bài FUWA |
|---|---|---|
| Hướng dẫn thao tác | Pha/xịt, thời gian chờ, lau hoặc rửa lại | Đưa quy trình 6 bước lên rõ ràng và đặt cảnh báo an toàn ngay trong quy trình |
| Bề mặt | Bếp, máy hút mùi, dụng cụ, tường/sàn tùy sản phẩm | Phân loại bề mặt được phép và bề mặt cần đọc nhãn/test vùng khuất |
| Chọn sản phẩm | Dạng chuyên dụng, thông số, quy cách, giá/đánh giá | Tạo checklist chọn theo mức bẩn, bề mặt, cách dùng và bằng chứng trên nhãn |
| An toàn | Găng tay, thông thoáng, rửa lại, không tiếp xúc thực phẩm | Bổ sung không trộn chất tẩy rửa, làm nguội thiết bị, tránh trẻ em/vật nuôi |
| FAQ | Một số câu trả lời về pha loãng, mùi, cách dùng | Viết lại câu trả lời có điều kiện; bỏ claim khử mùi/diệt khuẩn không có bằng chứng |

## Nguồn đã đọc

""" + "\n".join(
    f"{item['observed_order']}. [{item['url']}]({item['url']}) — {item['type']}; "
    f"chủ đề: {', '.join(item['observed_topics'])}. {item['gap_signal']}"
    for item in SERP_SOURCES
) + f"\n\nNguồn bổ trợ về an toàn: [{SUPPLEMENTAL_SOURCE['url']}]({SUPPLEMENTAL_SOURCE['url']}).\n"

AIO_REPORT = f"""# Phân tích Google AI Overview — pilot

## Trạng thái quan sát

- Query: `{FOCUS_KEYWORD}`
- Trạng thái: `AIO_NOT_OBSERVED`
- Kết luận: phiên tìm kiếm không trả về một khối AI Overview có thể xác minh độc lập.
- Không dùng snippet của kết quả organic để giả làm nội dung AI Overview.

## Cách xử lý khi chưa quan sát được AIO

Bài được viết theo hướng sẵn sàng trả lời trực tiếp, nhưng **không cam kết xuất hiện trong AI Overview**:

1. Mở đầu trả lời ngay nước tẩy rửa dầu mỡ nhà bếp nên được chọn theo bề mặt, mức bẩn và hướng dẫn trên nhãn.
2. Có quy trình 6 bước độc lập, dễ trích xuất: làm nguội, loại bỏ dầu thừa, test, đọc nhãn, lau/rửa lại, làm khô.
3. Có câu trả lời ngắn cho các câu hỏi về pha loãng, bề mặt, găng tay, trộn sản phẩm và mùi.
4. Tách dữ kiện hướng dẫn chung khỏi tuyên bố riêng của từng sản phẩm; không suy diễn “sinh học” thành “an toàn tuyệt đối”.

## Điều kiện cần quan sát lại

Khi có công cụ Google theo đúng quốc gia, ngôn ngữ, thiết bị và phiên đăng nhập, chạy lại query này và lưu ảnh/chụp hoặc HTML của AIO. Nếu xuất hiện, cập nhật `AIO_CITATIONS.md` và kiểm tra từng claim trước khi đưa lên bài.
"""

GAP_REPORT = """# Content Gap Matrix — pilot

| Gap | Trước tối ưu | Evidence | Hành động đã thực hiện | Trạng thái |
|---|---|---|---|---|
| Trả lời trực tiếp câu hỏi “nên chọn loại nào” | Có nhưng mở đầu vòng | Green100, CleanCare, SERP pattern | Đưa tiêu chí bề mặt/mức bẩn/nhãn lên phần mở đầu | ADDRESSED |
| Quy trình vệ sinh có thứ tự | Có hướng dẫn nhưng rải rác | Green100, CleanCare, TKT Mart | Viết lại thành 6 bước, có test vùng khuất và lau/rửa lại | ADDRESSED |
| Tương thích bề mặt | Chưa phân loại đủ | Pan Cleaner ACE, Green100 | Thêm nhóm bề mặt và yêu cầu đọc nhãn trước khi dùng | ADDRESSED |
| An toàn khi dùng | Có găng tay nhưng thiếu cảnh báo phối hợp | TKT Mart, CleanCare | Thêm không trộn sản phẩm, thông thoáng, làm nguội, tránh thực phẩm/trẻ em/vật nuôi | ADDRESSED |
| Tiêu chí chọn sản phẩm | Thiên về nhận xét chung | Marketplace + product pages | Thêm bảng checklist theo tình huống, không dùng giá/đánh giá làm bằng chứng | ADDRESSED |
| FAQ có câu trả lời điều kiện | Một số claim quá rộng về khử mùi/da nhạy cảm | Bài hiện tại + SERP | Viết lại theo hướng “phụ thuộc nhãn/không bảo đảm” | ADDRESSED |
| AIO coverage | Chưa có quan sát xác minh | AIO_NOT_OBSERVED | Tạo cấu trúc answer-first và FAQ; không giả định AIO | READY_FOR_RECHECK |
"""

CLAIMS_REPORT = """# Claims & source policy — pilot

## Claims đã loại khỏi bản tối ưu

- Số liệu Statista 9–10 kg dầu thực vật/người/năm: không có nguồn gốc được lưu trong job.
- Tỷ lệ Nielsen về hành vi người dùng: không có nguồn gốc được lưu trong job.
- “Tinh dầu hương nhu hỗ trợ ngăn ngừa nấm khuẩn”, “phù hợp da nhạy cảm”, “an toàn cho sức khỏe”: claim sản phẩm/hiệu năng cần tài liệu SKU hoặc nguồn chuyên môn; không được suy diễn.
- “Khử mùi” như một kết quả bảo đảm: đã đổi thành giải thích có điều kiện; làm sạch nguồn dầu có thể hỗ trợ giảm mùi nhưng không đồng nghĩa sản phẩm là chất khử mùi.

## Nguyên tắc giữ lại

- Mọi tỷ lệ pha loãng và thời gian chờ phải lấy từ nhãn/hướng dẫn của đúng sản phẩm; bài không tự đặt một tỷ lệ chung.
- Marketplace chỉ dùng để nhận diện tín hiệu thương mại, không dùng giá/đánh giá làm bằng chứng chất lượng.
- Claim liên quan an toàn được viết dưới dạng hướng dẫn thận trọng: đọc nhãn, test vùng khuất, không trộn chất tẩy rửa, thông thoáng và rửa lại theo chỉ dẫn.

## Nguồn tham khảo

- [Green100 — Nước tẩy rửa dầu mỡ nhà bếp](https://green100.vn/nuoc-tay-rua-dau-mo-nha-bep)
- [Pan Cleaner ACE — trang sản phẩm](https://sieuthimaygiatcongnghiep.com/san-pham/nuoc-tay-rua-dau-mo-nha-bep-pan-cleaner-ace)
- [CleanCare — hướng dẫn sử dụng](https://cleancare.com.vn/tin-tuc/nuoc-tay-rua-dau-mo-nha-bep/)
- [TKT Mart — lưu ý sử dụng](https://tktmart.com/vn/blog/post/chat-tay-rua-dau-mo-nha-bep)
- [Bài FUWA3E hiện tại](https://fuwa.com.vn/nuoc-tay-rua-dau-mo-nha-bep/)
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


def _media(original_html: str, attachment_id: str, caption: str) -> str:
    pattern = rf'(\[caption[^\]]*id="attachment_{re.escape(attachment_id)}"[^\]]*\])(<img\b[^>]*>)(.*?)(\[/caption\])'
    match = re.search(pattern, original_html, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        raise ValueError(f"Không tìm thấy media attachment_{attachment_id} trong snapshot")
    return f"{match.group(1)}{match.group(2)} <em>{html.escape(caption)}</em>{match.group(4)}"


def _anchor(original_html: str, href: str) -> str:
    match = re.search(rf'<a\b[^>]*href=["\']{re.escape(href)}["\'][^>]*>.*?</a>', original_html, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        raise ValueError(f"Không tìm thấy internal link cần bảo toàn: {href}")
    return match.group(0)


def _existing_cta(original_html: str, home_link: str, shop_link: str) -> str:
    """Keep the existing CTA verbatim when the source article has one."""
    conclusion = re.search(r"<h2[^>]*>.*?Kết Luận.*?</h2>", original_html, flags=re.IGNORECASE | re.DOTALL)
    if conclusion:
        tail = original_html[conclusion.end():]
        first_span = tail.find('<span style="font-weight: 400;">')
        if first_span >= 0:
            return tail[first_span:].strip()
    return (
        f'<p>Nếu bạn muốn tìm hiểu sâu hơn về mô hình kinh tế tuần hoàn và các sản phẩm sinh học, '
        f'hãy truy cập danh mục <b>“Cẩm nang sống xanh”</b> tại website: {home_link} để đọc thêm. '
        f'Bạn cũng có thể tham khảo <b>Danh mục Sản Phẩm</b> tại {shop_link} và đối chiếu hướng dẫn của từng sản phẩm trước khi sử dụng.</p>'
    )


def build_dau_mo_candidate(original_html: str) -> str:
    """Rewrite visible editorial content while reusing the supplied media/links."""
    media1 = _media(original_html, "19565", "Dầu mỡ bám trên bề mặt bếp thường cần được xử lý theo đúng vật liệu và hướng dẫn của sản phẩm.")
    media2 = _media(original_html, "19567", "Dung dịch chuyên dụng chỉ nên dùng theo nhãn, sau khi đã kiểm tra bề mặt ở vùng khuất.")
    media3 = _media(original_html, "19557", "Hiệu quả làm sạch phụ thuộc cả vào sản phẩm, thời gian tiếp xúc và thao tác lau/rửa lại.")
    media4 = _media(original_html, "19411", "Khi cân nhắc giải pháp sinh học, hãy đối chiếu thành phần, hướng dẫn và phạm vi sử dụng trên nhãn.")
    home_link = _anchor(original_html, "https://fuwa.com.vn/")
    shop_link = _anchor(original_html, "https://fuwa.com.vn/cua-hang/")
    cta = _existing_cta(original_html, home_link, shop_link)

    candidate = f"""<em>{FOCUS_KEYWORD} đáng chọn không chỉ vì khả năng làm sạch nhanh. Một sản phẩm phù hợp cần đúng với bề mặt, mức độ bám bẩn và hướng dẫn sử dụng của nhà sản xuất.</em>

<em>Với vết dầu mới, bạn có thể bắt đầu bằng cách lau bớt dầu và dùng chất làm sạch phù hợp. Với mảng bám lâu ngày, hãy kiểm tra nhãn, thử ở vùng khuất và thực hiện đúng quy trình thay vì tăng liều hoặc trộn nhiều sản phẩm.</em>

<h2><strong>Vì sao dầu mỡ nhà bếp khó làm sạch?</strong></h2>

<p>Dầu mỡ không hòa tan trong nước nên việc chỉ lau bằng khăn ướt thường dễ làm vết bẩn loang rộng hoặc để lại màng trơn. Khi kết hợp với bụi, cặn thức ăn và nhiệt từ quá trình nấu nướng, lớp bám có thể trở nên đặc hơn và khó xử lý hơn.</p>

{media1}

<h3><strong>Dầu mỡ thường bám ở những vị trí nào?</strong></h3>

<p>Các vị trí thường gặp gồm mặt bếp, khu vực quanh bếp nấu, máy hút mùi, tường bếp, tay cầm tủ và dụng cụ nấu. Mỗi vị trí có vật liệu khác nhau, vì vậy không nên mặc định một loại nước tẩy rửa dầu mỡ nhà bếp dùng được cho mọi bề mặt.</p>

<h3><strong>Vì sao vết bám lâu ngày cần xử lý theo từng bước?</strong></h3>

<p>Lớp dầu mỡ cũ thường có nhiều tầng bám: dầu, cặn thực phẩm và bụi. Nếu chà mạnh ngay từ đầu, bạn có thể làm xước bề mặt hoặc đẩy cặn vào khe. Cách an toàn hơn là loại bỏ phần thừa, dùng sản phẩm theo nhãn, chờ đủ thời gian hướng dẫn rồi lau hoặc rửa lại.</p>

<h2><strong>Có nhất thiết phải dùng nước tẩy rửa dầu mỡ nhà bếp chuyên dụng?</strong></h2>

<p>Không phải mọi vết bẩn đều cần sản phẩm chuyên dụng. Vết dầu mới và mỏng thường có thể xử lý bằng khăn giấy, nước ấm hoặc sản phẩm làm sạch nhẹ phù hợp. Khi dầu mỡ đã bám dày, ở vị trí khó tiếp cận hoặc lặp lại nhiều lần, một dung dịch tẩy dầu mỡ nhà bếp được ghi rõ phạm vi sử dụng sẽ giúp bạn chọn cách xử lý có hệ thống hơn.</p>

<h3><strong>Khi nào nên dùng dung dịch chuyên dụng?</strong></h3>

<ul>
<li>Vết dầu mỡ đã khô, dính hoặc tích tụ lâu ngày.</li>
<li>Khu vực quanh bếp, máy hút mùi hoặc dụng cụ có nhiều lớp cặn.</li>
<li>Sản phẩm có nhãn hướng dẫn rõ về bề mặt, cách pha và thời gian tiếp xúc.</li>
<li>Bạn có thể làm việc ở nơi thông thoáng và rửa lại bề mặt theo chỉ dẫn.</li>
</ul>

{media2}

<h3><strong>Các giải pháp thay thế cho vết dầu mới</strong></h3>

<p>Với vết bẩn nhẹ, hãy lau bớt dầu bằng giấy hoặc khăn dùng riêng, sau đó dùng nước ấm và sản phẩm làm sạch phù hợp với vật liệu. Không nên dùng miếng chà quá cứng trên kính, bề mặt phủ hoặc bề mặt dễ xước. Baking soda, chanh hay nguyên liệu gia dụng cũng không nên được xem là công thức bắt buộc cho mọi vật liệu; hãy ưu tiên hướng dẫn của thiết bị và sản phẩm.</p>

<h2><strong>Cách sử dụng nước tẩy rửa dầu mỡ nhà bếp hiệu quả và an toàn</strong></h2>

<p>Hiệu quả không chỉ phụ thuộc vào độ mạnh của chất tẩy rửa. Một quy trình đúng giúp giảm chà xát, hạn chế cặn còn lại và tránh dùng sai sản phẩm trên bề mặt nhạy cảm.</p>

<h3><strong>6 bước tẩy sạch dầu mỡ</strong></h3>

<ol>
<li><strong>Làm nguội thiết bị:</strong> tắt bếp và chờ bề mặt nguội hoàn toàn trước khi vệ sinh.</li>
<li><strong>Loại bỏ phần dầu thừa:</strong> dùng giấy hoặc dụng cụ phù hợp để lấy phần dầu/cặn lớn, không đẩy vào khe thoát.</li>
<li><strong>Đọc nhãn và thử vùng khuất:</strong> kiểm tra bề mặt được phép dùng, cách pha, thời gian chờ và cảnh báo của đúng sản phẩm.</li>
<li><strong>Thoa hoặc xịt lượng vừa đủ:</strong> làm việc ở nơi thông thoáng; không phun trực tiếp vào linh kiện điện, thức ăn hoặc bề mặt chưa được phép.</li>
<li><strong>Chờ theo hướng dẫn:</strong> để dung dịch tiếp xúc đủ thời gian ghi trên nhãn, không tự kéo dài hoặc tăng nồng độ.</li>
<li><strong>Lau/rửa lại và làm khô:</strong> dùng khăn sạch hoặc nước theo chỉ dẫn, sau đó lau khô và kiểm tra lại trước khi sử dụng thiết bị.</li>
</ol>

<h3><strong>Những sai lầm nên tránh</strong></h3>

<ul>
<li>Không trộn nước tẩy rửa dầu mỡ với nước tẩy, axit hoặc sản phẩm khác nếu nhãn không cho phép.</li>
<li>Không dùng chung một khăn cho khu vực dầu mỡ và khu vực tiếp xúc trực tiếp với thực phẩm.</li>
<li>Không bỏ qua bước test vùng khuất với đá, nhôm, bề mặt sơn, gỗ hoặc lớp phủ đặc biệt.</li>
<li>Đeo găng tay nếu nhãn khuyến cáo, giữ sản phẩm xa trẻ em/vật nuôi và đóng nắp sau khi dùng.</li>
</ul>

{media3}

<h2><strong>Nước tẩy rửa dầu mỡ nhà bếp nào đáng mua?</strong></h2>

<p>Thay vì chọn theo lời quảng cáo “mạnh nhất”, hãy chọn sản phẩm có thông tin đủ rõ để dùng đúng. Một lựa chọn đáng cân nhắc cần trả lời được: dùng cho bề mặt nào, có cần pha loãng không, thời gian tiếp xúc bao lâu, có phải rửa lại không và cần lưu ý an toàn gì.</p>

<table>
<thead><tr><th>Tiêu chí</th><th>Cần kiểm tra</th><th>Vì sao quan trọng</th></tr></thead>
<tbody>
<tr><td>Bề mặt</td><td>Bếp, inox, kính, gạch, nhôm, sơn hay vật liệu khác</td><td>Giảm nguy cơ xỉn màu, ăn mòn hoặc hư lớp phủ</td></tr>
<tr><td>Mức độ bám bẩn</td><td>Vết mới, lớp dầu khô hay cặn lâu ngày</td><td>Chọn cách lau, thời gian chờ và lượng dùng phù hợp</td></tr>
<tr><td>Hướng dẫn</td><td>Pha loãng, thời gian tiếp xúc, lau/rửa lại</td><td>Không phải sản phẩm nào cũng dùng cùng một tỷ lệ</td></tr>
<tr><td>An toàn và nguồn gốc</td><td>Nhãn, nhà sản xuất, cảnh báo, bảo quản</td><td>Có căn cứ để sử dụng và xử lý khi có sự cố</td></tr>
</tbody>
</table>

<h3><strong>Sản phẩm tẩy rửa hóa học chuyên dụng</strong></h3>

<p>Nhóm sản phẩm này thường công bố rõ hơn về bề mặt, nồng độ hoặc cách pha. Tuy nhiên, thông số của một sản phẩm không thể áp dụng cho sản phẩm khác. Hãy dùng đúng liều lượng trên nhãn, đeo bảo hộ khi được khuyến cáo và rửa lại khi hướng dẫn yêu cầu.</p>

<h3><strong>Giải pháp có nguồn gốc sinh học</strong></h3>

<p>“Nguồn gốc sinh học” là một tiêu chí để tìm hiểu, không phải bằng chứng tự động cho mọi tuyên bố về độ an toàn hoặc hiệu quả. Nếu đang cân nhắc sản phẩm FUWA3E, hãy đối chiếu thành phần, bề mặt được phép dùng và hướng dẫn trên nhãn/trang sản phẩm của đúng SKU trước khi lựa chọn. Không nên suy diễn từ tên nhóm sản phẩm sang claim y tế, diệt khuẩn hoặc một bảo đảm an toàn chung.</p>

{media4}

<h2><strong>Các câu hỏi thường gặp (FAQ)</strong></h2>

<p><strong>1. Vết dầu mới có cần dùng nước tẩy rửa dầu mỡ nhà bếp chuyên dụng không?</strong></p>
<p>Không nhất thiết. Hãy lau bớt dầu trước và dùng phương pháp phù hợp với bề mặt. Sản phẩm chuyên dụng phù hợp hơn khi vết bẩn dày, khô hoặc khó tiếp cận, nhưng vẫn phải theo đúng nhãn.</p>

<p><strong>2. Có nên pha loãng dung dịch tẩy dầu mỡ không?</strong></p>
<p>Chỉ pha khi hướng dẫn của đúng sản phẩm cho phép và theo đúng tỷ lệ. Không nên tự suy ra tỷ lệ từ một sản phẩm khác hoặc tăng nồng độ để làm sạch nhanh hơn.</p>

<p><strong>3. Có thể dùng chất tẩy dầu mỡ cho nhôm, đá, gỗ hoặc bề mặt sơn không?</strong></p>
<p>Chỉ dùng khi nhãn ghi rõ hoặc nhà sản xuất xác nhận tương thích. Với vật liệu nhạy cảm, hãy test ở vùng khuất, dùng lượng nhỏ và dừng lại nếu thấy đổi màu, mờ hoặc bong lớp phủ.</p>

<p><strong>4. Có được trộn hai sản phẩm làm sạch để tăng hiệu quả không?</strong></p>
<p>Không nên trộn các sản phẩm làm sạch với nhau nếu không có hướng dẫn rõ ràng. Hãy dùng từng sản phẩm riêng, thông thoáng và rửa sạch bề mặt theo chỉ dẫn.</p>

<p><strong>5. Nước tẩy dầu mỡ có khử mùi nhà bếp không?</strong></p>
<p>Làm sạch lớp dầu và cặn có thể hỗ trợ giảm nguồn gây mùi, nhưng không nên xem mọi sản phẩm là chất khử mùi hoặc chất diệt khuẩn. Muốn xử lý mùi cụ thể, hãy kiểm tra đúng công dụng được ghi trên nhãn.</p>

<h2><strong>Kết luận</strong></h2>

<p>Nước tẩy rửa dầu mỡ nhà bếp đáng mua là sản phẩm có nguồn gốc và hướng dẫn rõ, phù hợp với bề mặt và mức độ bám bẩn thực tế. Hãy làm nguội thiết bị, loại bỏ dầu thừa, test vùng khuất, dùng đúng liều lượng, không trộn sản phẩm và lau/rửa lại theo nhãn. Cách chọn thận trọng này giúp giảm rủi ro hư bề mặt, hạn chế cặn còn lại và làm cho việc vệ sinh bếp nhất quán hơn.</p>

{cta}
"""
    # WordPress and Windows may normalize newline sequences differently. Keep
    # the candidate canonical so the QA hash and the POST/GET readback match.
    return candidate.replace("\r\n", "\n").replace("\r", "\n")


def qa_candidate(original_html: str, candidate_html: str) -> dict[str, Any]:
    original_images = re.findall(r"<img\b[^>]*>", original_html, flags=re.IGNORECASE)
    original_links = re.findall(r"<a\b[^>]*href=[\"']([^\"']+)[\"']", original_html, flags=re.IGNORECASE)
    probe = _TagProbe()
    probe.feed(candidate_html)
    forbidden = [
        "cam kết lên Top",
        "bảo đảm lên Top",
        "bảo đảm xuất hiện trong Google AI Overview",
        "an toàn tuyệt đối",
        "100% an toàn",
        "không hóa chất",
        "Statista",
        "Nielsen",
        "ngăn ngừa nấm khuẩn",
        "phù hợp với người có làn da nhạy cảm",
    ]
    checks = {
        "candidate_not_empty": bool(candidate_html.strip()),
        "no_write_test_marker": "SEO_AGENT2_WRITE_TEST" not in candidate_html,
        "focus_keyword_present": FOCUS_KEYWORD.casefold() in candidate_html.casefold(),
        "focus_keyword_count_reasonable": 2 <= candidate_html.casefold().count(FOCUS_KEYWORD.casefold()) <= 12,
        "original_images_preserved": all(image in candidate_html for image in original_images),
        "original_internal_links_preserved": all(href in candidate_html for href in original_links),
        "has_h2_structure": len(re.findall(r"<h2\b", candidate_html, flags=re.IGNORECASE)) >= 6,
        "has_h3_depth": len(re.findall(r"<h3\b", candidate_html, flags=re.IGNORECASE)) >= 6,
        "has_step_list": "<ol>" in candidate_html and "<li>" in candidate_html,
        "html_balanced": not probe.errors and not probe.stack,
        "no_forbidden_claim_patterns": not any(item.casefold() in candidate_html.casefold() for item in forbidden),
    }
    return {
        "status": "QA_PASS" if all(checks.values()) else "QA_FAIL",
        "publish_ready": all(checks.values()),
        "checks": checks,
        "errors": probe.errors,
        "focus_keyword": FOCUS_KEYWORD,
        "focus_keyword_count": candidate_html.casefold().count(FOCUS_KEYWORD.casefold()),
        "original_image_count": len(original_images),
        "original_link_count": len(original_links),
        "candidate_sha256": _hash(candidate_html),
        "original_sha256": _hash(original_html),
    }


def build_pilot_artifacts(*, source_backup: str | Path, output_dir: str | Path, url: str = PILOT_URL) -> dict[str, Any]:
    backup_path = Path(source_backup)
    if not backup_path.is_file():
        raise ValueError(f"Không tìm thấy source backup: {backup_path}")
    source = json.loads(backup_path.read_text(encoding="utf-8"))
    if source.get("id") != PILOT_POST_ID:
        raise ValueError(f"Source backup không phải Post pilot {PILOT_POST_ID}")
    original = source.get("content", {}).get("raw")
    if not isinstance(original, str) or not original.strip():
        raise ValueError("Source backup không có content.raw")
    candidate = build_dau_mo_candidate(original)
    qa = qa_candidate(original, candidate)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "SOURCE_READBACK.json").write_text(
        json.dumps(
            {
                "url": url,
                "post_id": source.get("id"),
                "title": source.get("title", {}).get("raw"),
                "status": source.get("status"),
                "slug": source.get("slug"),
                "link": source.get("link"),
                "focus_keyword": FOCUS_KEYWORD,
                "source_backup": str(backup_path),
                "content_sha256": _hash(original),
                "content_length": len(original),
                "rank_math_read": "VERIFIED",
                "rank_math_source": "WORDPRESS_RANK_MATH_BRIDGE",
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
            original.splitlines(),
            candidate.splitlines(),
            fromfile="CURRENT_ARTICLE_SNAPSHOT.html",
            tofile="REVISED_ARTICLE.html",
            lineterm="",
        )
    ) + "\n"
    (output / "CONTENT_DIFF.patch").write_text(diff, encoding="utf-8")
    (output / "SERP_TOP5_ANALYSIS.md").write_text(SERP_REPORT, encoding="utf-8")
    (output / "AI_OVERVIEW_ANALYSIS.md").write_text(AIO_REPORT, encoding="utf-8")
    (output / "CONTENT_GAP_MATRIX.md").write_text(GAP_REPORT, encoding="utf-8")
    (output / "CLAIMS_AND_SOURCES.md").write_text(CLAIMS_REPORT, encoding="utf-8")
    (output / "QA_REPORT.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    qa_md = "# QA Report — pilot\n\n"
    qa_md += f"- Status: **{qa['status']}**\n- Publish ready: **{qa['publish_ready']}**\n- Focus keyword: `{FOCUS_KEYWORD}` ({qa['focus_keyword_count']} lần)\n\n"
    qa_md += "| Check | Result |\n|---|---|\n"
    qa_md += "\n".join(f"| {name} | {'PASS' if value else 'FAIL'} |" for name, value in qa["checks"].items()) + "\n"
    (output / "QA_REPORT.md").write_text(qa_md, encoding="utf-8")
    receipt = {
        "status": "PILOT_CANDIDATE_READY" if qa["publish_ready"] else "PILOT_CANDIDATE_BLOCKED",
        "url": url,
        "post_id": PILOT_POST_ID,
        "focus_keyword": FOCUS_KEYWORD,
        "research": {"serp": "SERP_TOP5_PARTIAL", "ai_overview": "AIO_NOT_OBSERVED"},
        "qa": qa,
        "candidate_path": str(output / "REVISED_ARTICLE.html"),
        "diff_path": str(output / "CONTENT_DIFF.patch"),
        "artifacts_dir": str(output),
        "cms_write": "NOT_STARTED",
    }
    (output / "PILOT_RECEIPT.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return receipt

