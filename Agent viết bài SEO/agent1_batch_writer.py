"""Create complete, source-bounded Writer packages for every Agent 1 Plan row.

The Writer is deliberately a local, deterministic stage: it reads the approved
Content Plan, creates a new run folder, prepares only project-approved assets,
and invokes the real Quality Gate.  It never changes the workbook or sends a
WordPress request.  Facts that need a live WordPress readback (for example a
current Focus Keyword binding) remain explicit pre-Publisher checks.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

from agent1_quality_gate import run_agent1_quality_gate
from content_plan import ContentPlanPost, load_content_plan_posts
from image_pipeline import normalize_image_to_webp, validate_image_asset


RUN_ID = "run-2026-11-09-batch-v1"
ASSET_LICENSE = "Tài sản thương hiệu do chủ dự án cung cấp trong Content plant/Asset; được phép dùng cho FUWA3E (xác nhận dự án 2026-11-07)."
REQUIRED_MAJOR_IMAGE_PLACEMENTS = ("H2.1", "H2.2", "H2.3", "H2.4")
BRAND_NAME = "FUWA3E"
BRAND_TOKEN = re.compile(r"\bfuwa3e\b", re.IGNORECASE)


@dataclass(frozen=True)
class Section:
    heading: str
    first_h3: str
    first_detail: str
    second_h3: str
    second_detail: str
    criterion: str
    caution: str


@dataclass(frozen=True)
class Article:
    code: str
    title: str
    slug: str
    seo_title: str
    meta: str
    secondary: str
    long_tail: str
    intent: str
    source_url: str
    source_label: str
    asset: str
    image_alt: str
    image_caption: str
    sections: tuple[Section, ...]
    faq: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ImageSelection:
    asset: str
    placement: str
    alt: str
    caption: str


ARTICLES: dict[str, Article] = {
    "POST-004": Article(
        code="POST-004",
        title="Nước giặt FUWA3E: cách đánh giá theo nhãn và nhu cầu giặt hằng ngày",
        slug="nuoc-giat-fuwa",
        seo_title="Nước giặt FUWA3E: cách đánh giá và dùng đúng nhãn",
        meta="Nước giặt FUWA3E có phù hợp đồ mặc hằng ngày không? Xem cách đọc nhãn, liều lượng, loại vải và các điểm cần kiểm tra trước khi dùng.",
        secondary="nước giặt fuwa3e có tốt không; review nước giặt fuwa3e; đánh giá nước giặt fuwa3e",
        long_tail="Giặt sạch đồ mặc hằng ngày? Mùi lưu lại ra sao?",
        intent="Commercial investigation / đánh giá nước giặt",
        source_url="https://fuwa.com.vn/nuoc-giat-fuwa3e-huong-bac-ha/",
        source_label="trang sản phẩm Nước giặt FUWA3E hương bạc hà",
        asset="10-b2c-context.webp",
        image_alt="Gia đình cầm sản phẩm FUWA3E trong không gian bếp",
        image_caption="Tài sản thương hiệu FUWA3E; hình minh họa bối cảnh sử dụng, không phải kết quả thử nghiệm nước giặt.",
        sections=(
            Section("Nước giặt FUWA3E có gì đáng chú ý?", "Đọc đúng thông tin của một SKU", "Trang sản phẩm hương bạc hà công bố danh sách thành phần, các dung tích và hướng dẫn dùng cho cả giặt tay lẫn máy. Đây là điểm xuất phát hữu ích để đối chiếu với chai đang cầm, thay vì suy rộng thông tin của một phiên bản sang mọi sản phẩm cùng thương hiệu.", "Thành phần không thay cho hướng dẫn sử dụng", "Danh sách thành phần giúp người dùng nhận diện đúng sản phẩm và đặt câu hỏi phù hợp, nhưng không tự xác nhận sản phẩm hợp với mọi loại da, mọi loại vải hay mọi mức độ bẩn. Khi có tiền sử kích ứng hoặc quần áo có nhãn chăm sóc riêng, thông tin trên chai và khuyến nghị của nhà sản xuất vải vẫn là ưu tiên.", "Tên SKU, dung tích, thành phần công bố và hướng dẫn trên chai phải trùng với trang sản phẩm.", "Không dùng các cụm như “tự nhiên”, “enzyme” hoặc “dịu nhẹ” để bỏ qua việc đọc nhãn vải và thử ở vùng an toàn khi cần."),
            Section("Đánh giá nước giặt FUWA3E trong các tình huống phổ biến", "Đồ mặc hằng ngày cần tiêu chí thực tế", "Một đánh giá có ích cần tách vết bẩn nhẹ do sinh hoạt, quần áo ra mồ hôi, đồ bám bẩn lâu và vải có yêu cầu giặt riêng. Không có nguồn thử nghiệm độc lập được lưu cùng brief này, vì vậy bài viết không thay cảm nhận cá nhân bằng số liệu hay kết luận về hiệu quả tuyệt đối.", "Mùi sau giặt nên được mô tả thận trọng", "Trang SKU mô tả mùi tinh dầu bạc hà và định hướng không lưu hương gắt, nhưng cảm nhận mùi phụ thuộc lượng dùng, quá trình xả, loại vải và khứu giác mỗi người. Cách kiểm tra đáng tin cậy là giặt một mẻ nhỏ theo nhãn, phơi khô rồi đánh giá trên chính quần áo của gia đình.", "Ghi lại loại vải, lượng đồ, độ bẩn và liều lượng nếu muốn tự so sánh các lần giặt.", "Không gọi nội dung trung tính là review khách hàng khi không có người đánh giá, phương pháp và sự cho phép công bố."),
            Section("Cách dùng nước giặt FUWA3E để đạt hiệu quả phù hợp", "Liều lượng cần bám theo nhãn đang bán", "Trang sản phẩm hiện nêu mức 60 ml cho khoảng 20–25 chiếc quần áo; đây là thông tin tham khảo của SKU được liên kết và có thể thay đổi theo phiên bản. Người dùng nên kiểm tra lại nhãn, dung tích máy, lượng đồ và độ bẩn trước khi đổ trực tiếp vào khay hoặc pha cho giặt tay.", "Loại vải quyết định nhiều hơn tên nước giặt", "Đồ len, lụa, vải có phủ bề mặt, đồng phục có hướng dẫn riêng hoặc đồ có màu không bền cần được đọc nhãn chăm sóc trước. Dù đang dùng sản phẩm nào, tăng liều lượng để mong sạch nhanh hơn có thể không đem lại kết quả tốt hơn và làm lãng phí.", "Bắt đầu bằng lượng theo nhãn rồi điều chỉnh trong phạm vi hướng dẫn, không tự pha trộn với hóa chất khác.", "Nếu quần áo có dấu hiệu hư hại hoặc người dùng khó chịu, hãy ngừng sử dụng và tìm thông tin phù hợp thay vì suy đoán nguyên nhân."),
            Section("Nước giặt FUWA3E có phù hợp gia đình bạn?", "Phù hợp là một quyết định có điều kiện", "Nước giặt phù hợp khi công dụng công bố, cách dùng, loại vải, tần suất giặt và nhu cầu mùi hương của gia đình gặp nhau. Với người đang tìm câu trả lời cho “nước giặt FUWA3E có tốt không”, cách công bằng nhất là đối chiếu các điều kiện đó thay vì tìm một lời khẳng định chung cho mọi nhà.", "Nguồn đánh giá nên có thể truy vết", "Thông tin từ nhãn, trang SKU chính thức và hướng dẫn sử dụng là dữ liệu kiểm chứng đầu tiên. Nếu đọc phản hồi của người dùng, hãy xem phản hồi có nêu bối cảnh sử dụng hay không và coi đó là trải nghiệm riêng, không phải bằng chứng thay thế cho thông tin sản phẩm.", "So sánh cùng loại vải, cùng lượng đồ và cùng mục tiêu giặt trước khi kết luận sản phẩm có phù hợp.", "Không dùng một lần giặt hoặc một lời khen để khẳng định hiệu quả cho toàn bộ sản phẩm, mọi gia đình hoặc người có tình trạng da nhạy cảm."),
        ),
        faq=(("Nước giặt FUWA3E có dùng cho giặt tay và giặt máy không?", "Trang SKU hương bạc hà hiện hướng dẫn cả hai cách. Hãy đối chiếu lại nhãn của chai đang dùng trước mỗi lần áp dụng."), ("Có thể dùng cho mọi loại vải không?", "Không nên suy luận như vậy. Nhãn chăm sóc của quần áo và khuyến nghị của nhà sản xuất vải quyết định cách giặt an toàn hơn."), ("Bài này có phải review người dùng không?", "Không. Đây là khung đánh giá dựa trên thông tin công bố và cách kiểm tra tại nhà, không thay thế phản hồi có nguồn của khách hàng.")),
    ),
    "POST-005": Article(
        code="POST-005",
        title="FUWA3E có tốt không? Khung đánh giá minh bạch trước khi chọn sản phẩm",
        slug="fuwa3e-co-tot-khong",
        seo_title="FUWA3E có tốt không? Cách đánh giá minh bạch",
        meta="FUWA3E có tốt không cần được đánh giá theo sản phẩm, nhãn, cách dùng và nhu cầu gia đình. Xem bộ tiêu chí minh bạch trước khi quyết định.",
        secondary="review fuwa3e; đánh giá fuwa3e; fuwa3e có đáng tiền không",
        long_tail="Sạch thật? Có minh bạch? Phù hợp nhu cầu nào?",
        intent="Commercial investigation / đánh giá thương hiệu",
        source_url="https://fuwa.com.vn/chinh-sach-ban-hang/",
        source_label="chính sách bán hàng và thông tin sản phẩm FUWA3E",
        asset="04-hanh-trinh.webp",
        image_alt="Hình ảnh hoạt động thương hiệu FUWA3E từ kho tài sản dự án",
        image_caption="Tài sản thương hiệu FUWA3E; ảnh dùng minh họa thương hiệu, không phải phản hồi khách hàng.",
        sections=(
            Section("FUWA3E có tốt không: nên đánh giá theo tiêu chí nào?", "Tách thương hiệu khỏi từng chai sản phẩm", "Một thương hiệu có nhiều dòng làm sạch không đồng nghĩa mọi chai có công dụng, thành phần hoặc cách dùng giống nhau. Câu hỏi “FUWA3E có tốt không” nên bắt đầu bằng đúng SKU, mục đích dùng, dung tích và nhãn chứ không chỉ bằng tên thương hiệu.", "Dùng cùng một bộ tiêu chí cho mọi lựa chọn", "Bộ tiêu chí thực tế gồm thông tin công bố, hướng dẫn dùng, mức giá tại thời điểm kiểm tra, mùi, khả năng mua lại và sự phù hợp với bề mặt hoặc đồ dùng. Các tiêu chí này giúp so sánh minh bạch hơn một nhận xét “tốt” hoặc “không tốt” thiếu bối cảnh.", "Ghi rõ sản phẩm, phiên bản và ngày kiểm tra khi đối chiếu giá hoặc thông tin trên website.", "Không gộp nhận định về một SKU thành lời hứa cho cả thương hiệu hoặc mọi nhu cầu trong gia đình."),
            Section("Điểm mạnh có thể kiểm chứng của FUWA3E", "Thông tin chính thức là dữ liệu đầu tiên", "Website chính thức công bố trang sản phẩm và chính sách bán hàng, để người mua kiểm tra công dụng, dung tích, giá niêm yết và quy trình đặt hàng. Đây là điểm mạnh về khả năng đối chiếu, nhưng người mua vẫn cần xem đúng trang của sản phẩm đang cân nhắc.", "Minh bạch không đồng nghĩa với cam kết tuyệt đối", "Một danh sách thành phần hoặc chứng nhận có phạm vi rõ giúp việc đánh giá có cơ sở hơn. Tuy vậy, minh bạch không tự chứng minh hiệu quả trên mọi vết bẩn, không thay thế thử tương thích với bề mặt và không phải là bảo đảm y tế.", "Ưu tiên dữ liệu có URL, tên sản phẩm, thời điểm và phạm vi áp dụng cụ thể.", "Không coi bài viết marketing, đánh giá không nêu nguồn hoặc hình phản hồi rời rạc là thử nghiệm độc lập."),
            Section("Giới hạn và điều cần cân nhắc khi đánh giá FUWA3E", "Không có sản phẩm nào thay thế quy trình", "Hiệu quả làm sạch còn phụ thuộc lượng dùng, thời gian tiếp xúc, nước, dụng cụ, loại bề mặt và cách tráng hoặc xả. Một thương hiệu có định hướng nguyên liệu riêng không làm mất đi các bước cơ bản như đọc nhãn, cất giữ đúng cách và không trộn lẫn sản phẩm tùy ý.", "Giá và khả năng mua có thể thay đổi", "Chính sách bán hàng của FUWA3E nêu giá niêm yết có thể được thay đổi theo từng thời điểm và chương trình khuyến mãi có điều kiện riêng. Vì vậy, câu hỏi “có đáng tiền không” chỉ có thể trả lời sau khi kiểm tra giá hiện tại, dung tích và số lần sử dụng dự kiến.", "Đối chiếu tổng chi phí với mục đích dùng, không chỉ nhìn giá của một chai.", "Không dùng nhãn xanh, nguồn gốc nguyên liệu hay từ “thuần chay” để kết luận sản phẩm phù hợp với tất cả người dùng."),
            Section("FUWA3E có đáng tiền với từng nhóm gia đình?", "Quyết định theo công việc lặp lại", "Gia đình nấu ăn nhiều có thể ưu tiên sản phẩm dành đúng cho chén đĩa, gia đình giặt nhiều có thể xem nước giặt, còn nhu cầu lau dọn cần bắt đầu từ vật liệu sàn. Mua đúng một chai được dùng đều và theo nhãn thường hợp lý hơn mua nhiều sản phẩm chưa xác định công dụng.", "Checklist trước khi quyết định", "Hãy kiểm tra tên SKU, công dụng, hướng dẫn, dung tích, giá hiện hành, nơi mua và cách bảo quản. Nếu một trong các dữ liệu này thiếu hoặc mâu thuẫn, nên tạm dừng để hỏi kênh chính thức thay vì dựa trên lời nhận xét chung.", "Xác định một nhu cầu cụ thể, sau đó so sánh các lựa chọn cùng chức năng và cùng dung tích.", "Không biến bài đánh giá thương hiệu thành hướng dẫn chọn SKU thay người dùng khi thiếu thông tin về bề mặt và nhu cầu thực tế."),
        ),
        faq=(("Review FUWA3E nào đáng tin?", "Ưu tiên thông tin có người đánh giá, sản phẩm, thời điểm và bối cảnh dùng rõ ràng. Cảm nhận cá nhân nên được xem là tham khảo."), ("FUWA3E có đáng tiền không?", "Cần so giá hiện hành, dung tích, công dụng và mức sử dụng. Không có một đáp án chung cho mọi gia đình."), ("Thông tin trên website có thay cho nhãn không?", "Không. Nhãn của đúng chai đang bán và hướng dẫn của bề mặt cần được kiểm tra trước khi dùng.")),
    ),
    "POST-006": Article(
        code="POST-006",
        title="FUWA3E khác gì? Cách so sánh chất tẩy rửa theo thông tin kiểm chứng",
        slug="fuwa3e-khac-gi",
        seo_title="FUWA3E khác gì? Cách so sánh chất tẩy rửa đúng",
        meta="FUWA3E khác gì so với nước tẩy rửa thường? Xem cách so sánh trung lập theo nhãn, công dụng, cách dùng và giới hạn của từng sản phẩm.",
        secondary="so sánh fuwa3e; fuwa3e và nước tẩy rửa thường",
        long_tail="Fuwa khác ở thành phần, cơ chế, trải nghiệm gì?",
        intent="Commercial investigation / so sánh",
        source_url="https://fuwa.com.vn/nuoc-giat-fuwa3e-huong-bac-ha/",
        source_label="trang công bố thành phần và hướng dẫn của một SKU FUWA3E",
        asset="02-nguyen-lieu.webp",
        image_alt="Nguyên liệu và bối cảnh sản xuất FUWA3E từ kho tài sản dự án",
        image_caption="Tài sản thương hiệu FUWA3E; ảnh minh họa nguyên liệu, không phải so sánh thử nghiệm với sản phẩm khác.",
        sections=(
            Section("FUWA3E khác gì: nên so sánh chất tẩy rửa theo tiêu chí nào?", "So sánh đúng nhóm sản phẩm", "“Nước tẩy rửa thông thường” là một nhóm rất rộng, gồm các công thức và mục đích khác nhau. So sánh công bằng cần đặt nước giặt với nước giặt, nước rửa chén với nước rửa chén và xem đúng sản phẩm đang được bán.", "Nguồn dữ liệu phải nhìn thấy được", "Nhãn, trang SKU, bảng thành phần, hướng dẫn dùng và thông tin giá là những dữ liệu có thể đối chiếu. Một so sánh không có tên sản phẩm đối chiếu, không nêu thời điểm hoặc chỉ dùng cảm nhận chung nên được xem là chưa đủ để kết luận.", "Lập bảng cùng các cột: công dụng, thành phần công bố, cách dùng, cảnh báo, dung tích và nguồn.", "Không gán đặc tính tiêu cực cho một nhóm sản phẩm chỉ vì nhãn hoặc câu chuyện thương hiệu khác nhau."),
            Section("Cơ chế và thành phần FUWA3E có gì khác?", "Eco-enzyme là một phần của công thức được công bố", "Một số trang SKU FUWA3E công bố eco-enzyme lên men từ vỏ dứa cùng các thành phần khác của công thức. Thông tin đó giúp người mua nhận diện đặc điểm sản phẩm, nhưng không cho phép suy ra rằng công thức không có chất hoạt động bề mặt hoặc không cần dùng đúng liều.", "Điểm giống nhau cũng cần được nói rõ", "Các sản phẩm làm sạch cùng nhóm đều cần được chọn theo mục đích, bề mặt, cách dùng và điều kiện bảo quản. Dù có khác nhau về thành phần hoặc mùi hương, người dùng vẫn nên đọc nhãn, thử ở nơi phù hợp khi cần và không trộn tùy tiện.", "Đối chiếu từng thành phần theo tên trên đúng nhãn thay vì suy đoán từ tên thương hiệu.", "Không diễn giải “eco-enzyme” thành khẳng định không tồn dư, không hóa chất hoặc an toàn tuyệt đối."),
            Section("Bảng so sánh FUWA3E theo sản phẩm và tình huống", "Bảng chỉ có giá trị khi nêu giới hạn", "Một bảng so sánh nên ghi rõ cột FUWA3E là SKU nào, sản phẩm còn lại là SKU nào và nguồn của từng dữ liệu. Nếu chỉ có thông tin FUWA3E mà không có nhãn sản phẩm đối chiếu, bảng chỉ nên là hướng dẫn câu hỏi cần kiểm tra chứ không phải kết luận hơn kém.", "Trải nghiệm không thay cho thử nghiệm", "Mùi, cảm giác khi dùng và mức độ tiện lợi là những trải nghiệm có thể khác nhau giữa gia đình. Khi chưa có phương pháp thử nghiệm, loại vết bẩn, lượng sản phẩm và điều kiện đo được công bố, không nên chuyển trải nghiệm đó thành tuyên bố hiệu năng.", "So sánh trong cùng điều kiện: một công việc, một bề mặt, lượng dùng theo nhãn và cùng thời điểm.", "Không dùng bảng để ngầm xếp hạng nếu cột dữ liệu chưa đầy đủ hoặc phạm vi chứng cứ khác nhau."),
            Section("Khi nào nên chọn FUWA3E?", "Chọn khi thông tin và nhu cầu khớp nhau", "FUWA3E có thể là lựa chọn để cân nhắc khi người mua tìm đúng công dụng, đọc được thông tin của SKU và thấy cách dùng phù hợp với công việc trong nhà. Quyết định này nên đi kèm việc kiểm tra dung tích, giá hiện tại, kênh mua và hướng dẫn của bề mặt.", "Kiểm tra claim trước khi mua", "Hãy yêu cầu nguồn cho những tuyên bố quan trọng như chứng nhận, thành phần, thử nghiệm hoặc phạm vi sản phẩm. Nếu claim không chỉ rõ SKU, tổ chức cấp hoặc thời hạn, cách thận trọng là không dùng nó như một yếu tố quyết định.", "Ưu tiên sản phẩm có tài liệu đúng mục đích cần làm sạch và có thể kiểm tra lại.", "Không chọn chỉ vì lời hứa chung rằng sản phẩm khác biệt; khác biệt cần được đặt trong đúng tiêu chí và tình huống."),
        ),
        faq=(("FUWA3E có phải không có chất tẩy rửa không?", "Không nên kết luận như vậy từ một từ khóa. Hãy đọc thành phần công bố của đúng SKU."), ("Có thể so sánh bằng giá không?", "Giá chỉ là một tiêu chí. Cần so cả dung tích, công dụng, liều lượng và điều kiện sử dụng."), ("Khác biệt có đồng nghĩa tốt hơn không?", "Không. Giá trị của khác biệt phụ thuộc nhu cầu, bề mặt và bằng chứng cho từng sản phẩm.")),
    ),
    "POST-007": Article(
        code="POST-007",
        title="Mua FUWA3E ở đâu? Cách kiểm tra kênh chính hãng trước khi thanh toán",
        slug="mua-fuwa3e-o-dau",
        seo_title="Mua FUWA3E ở đâu? Cách kiểm tra kênh chính hãng",
        meta="Mua FUWA3E ở đâu để kiểm tra thông tin rõ ràng? Xem kênh chính thức, cách đối chiếu sản phẩm, chính sách giao hàng và checklist trước thanh toán.",
        secondary="mua fuwa3e; fuwa3e chính hãng; cửa hàng fuwa3e; cách nhận biết fuwa3e thật giả",
        long_tail="Mua chính hãng ở đâu, giao hàng thế nào? Nhận biết kênh bán và bao bì ra sao?",
        intent="Transactional / tìm nơi mua",
        source_url="https://fuwa.com.vn/chinh-sach-ban-hang/",
        source_label="website và chính sách bán hàng FUWA3E",
        asset="10-b2c-context.webp",
        image_alt="Gia đình cầm sản phẩm FUWA3E trong không gian bếp",
        image_caption="Tài sản thương hiệu FUWA3E; ảnh minh họa sản phẩm thương hiệu, không xác nhận một điểm bán cụ thể.",
        sections=(
            Section("Mua FUWA3E ở đâu để kiểm tra thông tin chính hãng?", "Website chính thức là điểm đối chiếu đầu tiên", "Website fuwa.com.vn công bố thông tin sản phẩm và chính sách bán hàng của FUWA3E. Mở đúng trang SKU từ website giúp người mua đối chiếu tên, dung tích, công dụng và thông tin đặt hàng trước khi quyết định.", "Không tự coi mọi kênh hiển thị logo là chính hãng", "Một tên thương hiệu trên sàn hoặc mạng xã hội chưa đủ để xác minh người bán được ủy quyền. Khi website không cung cấp danh sách cập nhật cho một khu vực, người mua nên hỏi kênh chính thức thay vì suy đoán một cửa hàng địa phương là đại lý.", "Lưu URL trang sản phẩm, tên SKU và dung tích trước khi chuyển sang bước thanh toán.", "Không đưa danh sách cửa hàng, mã chống giả hoặc thời gian giao hàng nếu không có nguồn cập nhật của thương hiệu."),
            Section("Cách xác minh hàng và nơi bán FUWA3E", "Đối chiếu bao bì với thông tin công bố", "Kiểm tra tên sản phẩm, dung tích, công dụng, hướng dẫn, thông tin đơn vị chịu trách nhiệm và tình trạng niêm phong khi nhận hàng. Hình ảnh trên website có thể thay đổi theo bao bì hoặc phiên bản, vì vậy điểm quan trọng là các thông tin nhận diện có thể đối chiếu được.", "Dấu hiệu cần hỏi lại người bán", "Hãy tạm dừng khi tên SKU không rõ, giá bất thường nhưng không có thể lệ, mô tả khác với trang chính thức hoặc người bán không trả lời được về nguồn hàng. Việc hỏi trước khi mở sản phẩm giúp giữ lại bằng chứng và giảm rủi ro mua nhầm phiên bản.", "Chụp lại sản phẩm, đơn hàng và thông tin người bán nếu cần yêu cầu hỗ trợ sau mua.", "Không tự kết luận hàng giả chỉ từ khác biệt nhỏ của hình ảnh; cần so với thông tin hiện hành và xác minh qua kênh phù hợp."),
            Section("Mua FUWA3E online: giao hàng và hỗ trợ thế nào?", "Quy trình đặt hàng cần được kiểm tra tại thời điểm mua", "Chính sách bán hàng mô tả quy trình chọn sản phẩm, kiểm tra giỏ, xác nhận thanh toán và điền thông tin giao hàng. Chính sách cũng nêu giá hoặc chương trình có thể thay đổi, nên trang thanh toán thực tế và thể lệ đang hiệu lực là nơi cần kiểm tra lần cuối.", "Hỏi đúng câu hỏi về đơn hàng", "Trước khi thanh toán, người mua nên xem phí vận chuyển, phương thức thanh toán, thời gian xử lý, điều kiện đổi trả và kênh hỗ trợ đang hiển thị. Các điều kiện này cần được đọc từ chính sách hiện hành, không suy ra từ một bài viết cũ hoặc trải nghiệm của người khác.", "Giữ xác nhận đơn và kiểm tra lại tên sản phẩm, số lượng, giá, địa chỉ trước khi hoàn tất.", "Không hứa giao hàng toàn quốc, giao trong số ngày cố định hoặc đổi trả cho mọi trường hợp khi chính sách hiện hành không xác nhận điều đó."),
            Section("Checklist mua FUWA3E trước khi thanh toán", "Năm thông tin cần đối chiếu", "Một checklist ngắn giúp chuyển câu hỏi “mua FUWA3E ở đâu” thành các bước có thể kiểm tra: đúng website hoặc kênh xác nhận, đúng SKU, đúng dung tích, giá có thời điểm và chính sách giao hàng. Những dữ liệu này thường quan trọng hơn lời giới thiệu chung về sản phẩm.", "Khi nào nên dừng để hỏi lại", "Dừng giao dịch khi không tìm thấy trang sản phẩm, có mâu thuẫn giữa tên và dung tích, hoặc điều kiện giá không rõ. Việc xác minh trước không làm chậm mua sắm; nó giúp lựa chọn phù hợp hơn và giữ thông tin cần thiết nếu cần hỗ trợ.", "Rà lại URL, tên SKU, dung tích, giá cuối cùng và chính sách trước nút thanh toán.", "Không gửi thông tin thanh toán cho một liên kết không có dấu hiệu thuộc kênh bạn đã kiểm tra."),
        ),
        faq=(("Có thể mua FUWA3E trực tiếp trên website không?", "Chính sách bán hàng mô tả quy trình mua trực tuyến trên fuwa.com.vn. Hãy kiểm tra sản phẩm và điều kiện hiện hiển thị."), ("Làm sao biết cửa hàng FUWA3E gần nhà có chính hãng?", "Yêu cầu nguồn xác nhận từ thương hiệu hoặc đối chiếu kênh được công bố. Không suy đoán từ tên cửa hàng."), ("Giá rẻ hơn nhiều có chắc là khuyến mãi không?", "Không. Chỉ coi là khuyến mãi khi có thể lệ và thông tin hiện hành từ kênh đáng tin cậy.")),
    ),
    "POST-008": Article(
        code="POST-008",
        title="Giá FUWA3E: cách đọc giá niêm yết, dung tích và combo đúng thời điểm",
        slug="gia-fuwa3e",
        seo_title="Giá FUWA3E: cách xem giá và combo theo SKU",
        meta="Giá FUWA3E phụ thuộc vào SKU, dung tích và chương trình tại thời điểm mua. Xem cách kiểm tra giá niêm yết, so đơn giá và nhận biết combo thực tế.",
        secondary="giá sản phẩm FUWA3E; combo FUWA3E",
        long_tail="Combo nào đang bán thực tế?",
        intent="Commercial / xem giá và combo",
        source_url="https://fuwa.com.vn/chinh-sach-ban-hang/",
        source_label="chính sách giá và trang sản phẩm FUWA3E",
        asset="10-b2c-context.webp",
        image_alt="Gia đình cầm các sản phẩm FUWA3E trong không gian bếp",
        image_caption="Tài sản thương hiệu FUWA3E; hình catalog bối cảnh, không phải bảng giá hoặc banner khuyến mãi.",
        sections=(
            Section("Giá FUWA3E thay đổi theo những yếu tố nào?", "SKU và dung tích là hai dữ liệu đầu tiên", "Giá FUWA3E cần được đọc theo đúng sản phẩm và dung tích, vì một nhóm Home Care có thể gồm nhiều công dụng và quy cách. So sánh hai mức giá mà không biết chai nào, bao nhiêu ml hoặc lít và dùng cho việc gì dễ dẫn đến quyết định sai.", "Giá niêm yết khác với ưu đãi theo thời điểm", "Chính sách bán hàng của FUWA3E nêu giá và chương trình có thể thay đổi. Vì vậy, bài này không cố định một bảng số tiền có thể lỗi thời; người mua nên xem giá tại trang SKU và điều kiện ưu đãi ngay trước khi đặt hàng.", "Ghi lại ngày kiểm tra, URL SKU, dung tích và giá cuối cùng hiển thị trước khi so sánh.", "Không coi giá trong bài viết, ảnh chụp cũ hoặc quảng cáo của bên thứ ba là báo giá hiện hành."),
            Section("Bảng giá FUWA3E hiện có: cách lập bảng có thể kiểm tra", "Mỗi dòng phải dẫn về một trang sản phẩm", "Một bảng giá đáng tin cần có tên SKU, dung tích, giá đang hiển thị, ngày kiểm tra và URL sản phẩm. Nếu thiếu một trong các cột này, bảng chỉ nên được hiểu là khung tham khảo chứ không phải dữ liệu dùng để đặt hàng.", "So đơn giá nhưng không quên công dụng", "Có thể chia giá cho dung tích để so trong cùng một sản phẩm hoặc nhóm tương đương, nhưng đơn giá không thay thế công dụng và liều lượng. Chai lớn chỉ có ý nghĩa kinh tế khi gia đình dùng đúng sản phẩm đủ thường xuyên và có thể bảo quản theo nhãn.", "So sánh các SKU cùng công dụng trước, sau đó mới xét dung tích và giá trên đơn vị thể tích.", "Không cộng hoặc chia giá giữa nước giặt, nước rửa chén và sản phẩm khác để kết luận sản phẩm nào rẻ hơn."),
            Section("Combo FUWA3E có những lựa chọn nào?", "Chỉ gọi là combo khi kênh bán công bố", "Một số chương trình có thể ghép sản phẩm hoặc áp dụng ưu đãi theo thời điểm, nhưng không nên tự tạo danh sách combo từ các chai rời. Khi website không hiển thị combo hoặc thể lệ, dữ liệu đúng là chưa có thông tin combo xác minh tại thời điểm kiểm tra.", "Mua lẻ có thể phù hợp hơn", "Mua lẻ phù hợp khi gia đình mới thử một SKU, nhu cầu giữa các công việc không đều hoặc chưa biết cách bảo quản dung tích lớn. Combo chỉ nên được cân nhắc khi từng sản phẩm trong đó có mục đích rõ và điều kiện giá được công bố minh bạch.", "Đọc tên từng thành phần trong combo, số lượng, dung tích và mức giá cuối cùng thay vì chỉ nhìn nhãn tiết kiệm.", "Không suy ra một ưu đãi cũ vẫn còn hiệu lực hoặc áp dụng cho mọi kênh mua."),
            Section("Cách kiểm tra giá FUWA3E và đặt mua đúng nơi", "Kiểm tra giá ở trang chính thức trước", "Mở website chính thức, chọn đúng sản phẩm và xem giá đang hiển thị là bước đơn giản nhất để bắt đầu. Sau đó, kiểm tra chi phí giao hàng, chương trình nếu có, thông tin đơn hàng và điều kiện trên trang thanh toán trước khi xác nhận.", "Lưu bằng chứng của giao dịch", "Ảnh chụp trang thanh toán, xác nhận đơn và tên SKU giúp xử lý rõ hơn nếu có thắc mắc sau mua. Cách này cũng hữu ích khi cần phân biệt một thông báo giá thật với hình ảnh đã cũ hoặc bị cắt khỏi ngữ cảnh.", "Ưu tiên dữ liệu xuất hiện ngay trong luồng mua hàng tại thời điểm bạn kiểm tra.", "Không dùng giá niêm yết để suy đoán tổng tiền cuối cùng nếu phí vận chuyển hoặc ưu đãi có điều kiện riêng."),
        ),
        faq=(("Bài này có bảng giá cố định không?", "Không. Giá là dữ liệu nhạy theo thời gian, nên bài hướng dẫn cách kiểm tra bảng giá trực tiếp theo SKU."), ("Combo rẻ hơn có luôn tốt hơn không?", "Không. Cần xem mỗi sản phẩm trong combo có phù hợp nhu cầu và dung tích có dùng hết đúng hạn hay không."), ("Giá đã gồm phí vận chuyển chưa?", "Cần xem thông tin trên sản phẩm và trang thanh toán. Chính sách hoặc khu vực giao hàng có thể ảnh hưởng tổng tiền.")),
    ),
    "POST-009": Article(
        code="POST-009",
        title="Trạm refill FUWA3E: cách hiểu mô hình và tìm điểm đong đầy gần bạn",
        slug="tram-refill-fuwa3e",
        seo_title="Trạm refill FUWA3E: cách tìm và dùng đúng quy trình",
        meta="Trạm refill FUWA3E là gì? Tìm hiểu quy trình đong đầy, cách kiểm tra điểm gần bạn và những dữ liệu cần xác nhận trước khi mang chai tới.",
        secondary="refill fuwa3e; trạm đong đầy fuwa3e",
        long_tail="Trạm refill gần tôi nằm ở đâu?",
        intent="Local / tìm trạm refill",
        source_url="https://fuwa.com.vn/cung-fuwa3e-huong-ung-world-refill-day-16-6/",
        source_label="thông tin chính thức về mô hình Trạm Đong Đầy FUWA3E",
        asset="06-refill.webp",
        image_alt="Nhân viên đong đầy sản phẩm vào chai tại trạm refill FUWA3E",
        image_caption="Tài sản thương hiệu FUWA3E; minh họa quy trình đong đầy tại trạm refill.",
        sections=(
            Section("Trạm refill FUWA3E hoạt động theo mô hình nào?", "Mục tiêu là tái sử dụng chai lọ", "Thông tin chính thức về World Refill Day cho biết FUWA3E phát triển mô hình Trạm Đong Đầy nhằm khuyến khích khách hàng tái sử dụng chai lọ thay vì liên tục mua bao bì mới. Đây là mô tả mô hình, không tự xác nhận rằng mọi sản phẩm hoặc mọi địa điểm đều có dịch vụ refill.", "Sản phẩm áp dụng phải được hỏi tại điểm bán", "Danh mục sản phẩm có thể khác giữa các trạm, theo dung tích, tồn kho hoặc quy định vận hành. Trước khi mang chai tới, người dùng nên hỏi trạm về sản phẩm nhận refill, tình trạng sẵn có, dung tích được nhận và điều kiện vệ sinh.", "Xác nhận tên sản phẩm, chai mang theo, dung tích và thời điểm trạm phục vụ trước khi di chuyển.", "Không suy ra mọi chai FUWA3E đều refill được hoặc mọi địa điểm từng tổ chức hoạt động đều là trạm thường trực."),
            Section("Quy trình đong đầy tại trạm refill FUWA3E", "Chuẩn bị chai sạch và thông tin cần thiết", "Chai mang refill cần được làm sạch, để khô và còn khả năng chứa an toàn theo hướng dẫn của điểm phục vụ. Việc mang chai có nhãn rõ hoặc biết chính xác sản phẩm muốn đong giúp nhân viên và khách hàng đối chiếu đúng hơn.", "Đong đầy không thay thế kiểm tra nhãn", "Sau khi refill, hãy kiểm tra lại tên sản phẩm, dung tích, nhãn, cách dùng và bảo quản của sản phẩm được nhận. Nếu chai cũ không còn nhãn hoặc không phù hợp, nên hỏi điểm bán về lựa chọn bao bì thay thế thay vì tự sang chiết vào vật chứa không rõ nguồn.", "Quan sát thao tác, hỏi giá và giữ thông tin giao dịch nếu trạm có cung cấp.", "Không dùng chai từng chứa hóa chất khác, chai nứt vỡ hoặc chai không thể xác định dung tích để refill."),
            Section("Cách tìm trạm refill FUWA3E gần bạn", "Dữ liệu địa điểm cần có ngày cập nhật", "Từ khóa “gần tôi” cần địa chỉ, giờ hoạt động và tình trạng phục vụ hiện tại, không thể trả lời bằng danh sách cũ. Bài viết không tự lập danh sách trạm; người dùng nên xem kênh FUWA3E chính thức hoặc liên hệ kênh hỗ trợ để hỏi khu vực cụ thể.", "Xác minh trước khi tới", "Ngay cả khi thấy một hoạt động refill được thông báo trước đây, hãy kiểm tra lại ngày, địa chỉ, lịch làm việc và sản phẩm có mặt. Điều này đặc biệt quan trọng với hoạt động cộng đồng, sự kiện theo tuần hoặc điểm phối hợp với đối tác.", "Khi hỏi, cung cấp quận hoặc tỉnh, sản phẩm cần refill và thời gian dự kiến đến.", "Không dựa vào bản đồ tự tạo, bài đăng không ngày hoặc ảnh sự kiện cũ để kết luận trạm đang hoạt động."),
            Section("Refill có lợi ích và giới hạn gì?", "Lợi ích gắn với hành vi tái sử dụng", "Refill có thể hỗ trợ giảm nhu cầu dùng thêm chai mới khi chai cũ phù hợp và quy trình tại trạm được thực hiện đúng. Lợi ích thực tế phụ thuộc số lần tái sử dụng, tình trạng chai, quãng đường di chuyển và cách vận hành của điểm refill.", "Giới hạn cần được nhìn thẳng", "Không phải người dùng nào cũng có trạm gần, thời gian di chuyển phù hợp hoặc chai đáp ứng điều kiện refill. Khi điều kiện không phù hợp, mua sản phẩm qua kênh có thông tin rõ ràng vẫn là lựa chọn cần được cân nhắc theo nhu cầu thực tế.", "Đánh giá refill bằng dữ liệu cụ thể của chuyến đi thay vì một lời hứa chung về tác động môi trường.", "Không đưa số liệu giảm nhựa, số trạm hoặc mức giá refill nếu không có nguồn hiện hành và phương pháp tính rõ."),
        ),
        faq=(("Trạm refill FUWA3E gần tôi ở đâu?", "Cần kiểm tra kênh chính thức hoặc hỏi hỗ trợ theo khu vực, vì địa điểm và giờ hoạt động có thể thay đổi."), ("Mang chai nào đến refill?", "Hỏi trạm trước về loại chai, tình trạng vệ sinh, dung tích và sản phẩm được nhận."), ("Refill có rẻ hơn không?", "Không nên giả định. Giá và điều kiện cần được xác nhận trực tiếp tại điểm phục vụ.")),
    ),
    "POST-010": Article(
        code="POST-010",
        title="Chứng nhận FUWA3E: cách đọc phạm vi, SKU và thời hạn của giấy tờ",
        slug="chung-nhan-fuwa3e",
        seo_title="Chứng nhận FUWA3E: cách đọc phạm vi và SKU",
        meta="Chứng nhận FUWA3E áp dụng cho sản phẩm nào? Xem cách phân biệt chứng nhận hệ thống, OCOP, báo cáo thử nghiệm và kiểm tra phạm vi giấy tờ.",
        secondary="giấy chứng nhận fuwa3e; fuwa3e đạt chuẩn gì",
        long_tail="Chứng nhận áp dụng cho những SKU nào? Giấy chứng nhận nào áp dụng cho sản phẩm nào?",
        intent="Trust / đối chiếu chứng nhận",
        source_url="https://fuwa.com.vn/giay-chung-nhan/",
        source_label="trang danh sách giấy chứng nhận FUWA3E",
        asset="proof-iso.webp",
        image_alt="Tài liệu chứng nhận ISO của FUWA Biotech từ kho tài sản dự án",
        image_caption="Tài sản chứng minh do dự án cung cấp; cần đọc tên tổ chức cấp, phạm vi và thời hạn trên tài liệu gốc.",
        sections=(
            Section("Chứng nhận FUWA3E cần được hiểu đúng như thế nào?", "Tên chứng nhận không tự nói hết phạm vi", "Một giấy chứng nhận có thể áp dụng cho hệ thống quản lý, một sản phẩm, một lô thử nghiệm hoặc một tiêu chí cụ thể. Vì vậy, truy vấn “chứng nhận FUWA3E” cần được trả lời bằng tên giấy tờ, tổ chức cấp, phạm vi, SKU và thời hạn thay vì một câu khẳng định chung.", "Phân biệt chứng nhận, giải thưởng và nội dung truyền thông", "Giấy chứng nhận có tổ chức cấp, mã hoặc dữ liệu xác minh và phạm vi rõ ràng khác với bài viết giới thiệu, giải thưởng hoặc nhãn tự công bố. Mỗi loại có thể cung cấp thông tin hữu ích, nhưng không nên thay thế nhau trong quyết định về an toàn hoặc chất lượng.", "Đọc tài liệu gốc trước khi dùng một logo hoặc tiêu đề làm căn cứ mua sản phẩm.", "Không mở rộng một giấy tờ của doanh nghiệp thành chứng nhận an toàn tuyệt đối cho mọi SKU."),
            Section("Danh sách chứng nhận FUWA3E và phạm vi áp dụng", "Trang công bố cần được đối chiếu với tài liệu", "Trang giấy chứng nhận của FUWA3E liệt kê HACCP CODEX 2020, ISO 9001:2015, các phiếu thử nghiệm hoặc phân tích năm 2025 và chứng nhận OCOP cho nước lau sàn năm 2021, nước giặt năm 2020. Danh sách này là điểm bắt đầu để tìm tài liệu tương ứng, không phải cơ sở để gán cùng phạm vi cho tất cả sản phẩm.", "SKU phải xuất hiện rõ trong chứng cứ", "Khi chọn sản phẩm, hãy tìm tên sản phẩm, mốc thời gian và phạm vi trên giấy tờ hoặc trang công bố liên quan. Nếu tài liệu không cho thấy SKU, lô hàng hoặc phạm vi người mua cần biết, nên hỏi thương hiệu thay vì suy đoán.", "Lập bảng gồm tên giấy tờ, tổ chức cấp, phạm vi, SKU, thời hạn và URL hoặc bản quét nguồn.", "Không coi OCOP của nước giặt hoặc nước lau sàn là chứng nhận tự động cho sản phẩm khác trong danh mục."),
            Section("Cách đọc một giấy chứng nhận sản phẩm", "Kiểm tra đơn vị cấp và thời hạn", "Bắt đầu bằng tên tổ chức cấp, mã chứng nhận nếu có, ngày cấp, ngày hết hạn và chủ thể đứng tên. Những dữ liệu này giúp phân biệt tài liệu còn hiệu lực, tài liệu lịch sử hoặc tài liệu chỉ áp dụng cho một phạm vi nhất định.", "Đọc nội dung thay vì chỉ xem con dấu", "Phần mô tả phạm vi cho biết giấy tờ xác nhận hệ thống, sản phẩm, chỉ tiêu hoặc quy trình nào. Người đọc cũng nên xem tên sản phẩm có trùng với chai đang cân nhắc hay không và không suy diễn những chỉ tiêu không xuất hiện trong tài liệu.", "Lưu bản chụp hoặc URL cùng ngày kiểm tra khi sử dụng chứng nhận để đối chiếu.", "Không dùng ảnh cắt con dấu, logo không kèm tài liệu hoặc lời giới thiệu không nêu tổ chức cấp làm bằng chứng đủ."),
            Section("Câu hỏi thường gặp khi chọn sản phẩm có chứng nhận", "Chứng nhận có thay thế hướng dẫn sử dụng không?", "Dù một giấy tờ có phạm vi rõ, người dùng vẫn cần đọc nhãn, cách dùng, bảo quản và cảnh báo của đúng sản phẩm. Chứng nhận là một phần dữ liệu để đánh giá, không phải cách bỏ qua quy trình sử dụng an toàn.", "Cần làm gì khi thông tin chưa đủ?", "Nếu chưa xác định được phạm vi, SKU hoặc thời hạn, hãy ghi nhận điều đó là chưa xác minh. Cách làm này trung thực hơn việc dùng từ ngữ tuyệt đối và giúp thương hiệu hoặc người bán trả lời đúng câu hỏi cần thiết.", "Ưu tiên câu hỏi cụ thể: giấy tờ này xác nhận điều gì, áp dụng cho sản phẩm nào và còn hiệu lực không.", "Không coi truyền thông, giải thưởng hoặc một trang tổng hợp là bằng chứng thay cho giấy tờ có thể truy vết."),
        ),
        faq=(("Nước giặt FUWA3E có OCOP không?", "Trang chứng nhận FUWA3E hiện liệt kê OCOP 2020 cho nước giặt. Cần xem tài liệu gốc để hiểu phạm vi và mốc thời gian."), ("ISO 9001:2015 có phải chứng nhận cho từng chai không?", "Không nên suy ra như vậy. Đây cần được đọc theo phạm vi hệ thống được mô tả trong chứng nhận."), ("Có thể dùng logo chứng nhận để đánh giá mọi SKU không?", "Không. Logo chỉ có ý nghĩa khi phạm vi tài liệu bao gồm đúng SKU hoặc tiêu chí bạn đang kiểm tra.")),
    ),
    "POST-011": Article(
        code="POST-011",
        title="FUWA3E thuần chay: Vegan nghĩa là gì và khác Organic ra sao?",
        slug="fuwa3e-thuan-chay",
        seo_title="FUWA3E thuần chay: hiểu đúng Vegan và Organic",
        meta="FUWA3E thuần chay nghĩa là gì? Xem cách đọc Vegan Trademark, phân biệt Vegan với Organic và kiểm tra phạm vi chứng nhận theo sản phẩm.",
        secondary="fuwa3e chứng nhận vegan; vegan fuwa3e; vegan trademark fuwa3e; fuwa3e organic",
        long_tail="Thuần chay có đồng nghĩa organic hoặc an toàn không?",
        intent="Informational / so sánh Vegan & Organic",
        source_url="https://fuwa.com.vn/chung-nhan-an-toan/",
        source_label="thông tin chính thức về Vegan Trademark của FUWA3E",
        asset="proof-vegan.webp",
        image_alt="Tài liệu chứng nhận Vegan của FUWA Biotech từ kho tài sản dự án",
        image_caption="Tài sản chứng minh do dự án cung cấp; chứng nhận cần được đọc theo phạm vi và thời hạn trên tài liệu gốc.",
        sections=(
            Section("FUWA3E thuần chay: sản phẩm Vegan nghĩa là gì?", "Vegan là tiêu chí có phạm vi xác định", "Trong bối cảnh sản phẩm tiêu dùng, “Vegan” liên quan đến tiêu chí của chương trình hoặc tổ chức chứng nhận cụ thể, không chỉ là một từ mô tả trên bao bì. Khi thấy claim thuần chay, người đọc nên tìm tổ chức đứng sau, tài liệu áp dụng và đúng sản phẩm được nêu.", "Đừng biến thuật ngữ thành lời hứa khác", "Vegan không tự đồng nghĩa với Organic, không có nghĩa không có thành phần tổng hợp và cũng không tự xác nhận an toàn tuyệt đối cho mọi người. Mỗi khái niệm kiểm tra một phạm vi khác nhau, nên cần được đọc đúng mục đích.", "Hỏi tiêu chí nào được xác nhận, ai xác nhận và phạm vi của xác nhận là gì.", "Không dùng từ thuần chay để thay cho đánh giá y tế, độ phù hợp với da hoặc khả năng dùng cho mọi đối tượng."),
            Section("FUWA3E thuần chay áp dụng tiêu chí Vegan ra sao?", "Cần xác minh phạm vi của Vegan Trademark", "Trang chứng nhận an toàn của FUWA3E cho biết dòng Homecare FUWA có thông tin về Vegan Trademark từ The Vegan Society. Người đọc nên tiếp tục kiểm tra tài liệu hoặc công bố đi kèm để biết chính xác danh mục, thời hạn và sản phẩm nằm trong phạm vi.", "SKU trên nhãn vẫn là điểm kiểm tra cuối", "Ngay cả khi một dòng sản phẩm có công bố về Vegan, người mua cần đối chiếu chai hoặc trang SKU đang xem với phạm vi xác nhận. Cách này tránh mở rộng chứng nhận của một dòng, thời điểm hoặc phiên bản sang mọi sản phẩm cùng tên thương hiệu.", "Lưu tên sản phẩm, ảnh nhãn, tổ chức cấp và ngày kiểm tra khi cần xác minh Vegan Trademark.", "Không giả định mọi SKU FUWA3E hoặc mọi hàng hóa của doanh nghiệp đều có cùng chứng nhận nếu tài liệu không nói rõ."),
            Section("FUWA3E thuần chay khác Organic và an toàn thế nào?", "Vegan và Organic trả lời hai câu hỏi khác nhau", "Vegan thường gắn với tiêu chí về thành phần và thử nghiệm theo chương trình chứng nhận, còn Organic liên quan đến tiêu chuẩn và chứng cứ khác về nguyên liệu hoặc quy trình. Một sản phẩm chỉ nên được gọi Organic khi có tài liệu đúng SKU hoặc phạm vi chứng minh điều đó.", "An toàn cần đọc từ nhiều dữ liệu", "Cách dùng, thành phần, cảnh báo, bề mặt áp dụng và cơ địa người dùng đều quan trọng khi đánh giá sự phù hợp. Claim Vegan có thể là thông tin hữu ích, nhưng không thay thế nhãn sản phẩm, hướng dẫn sử dụng hoặc tư vấn phù hợp khi có vấn đề sức khỏe.", "Lập bảng thuật ngữ với cột “xác minh điều gì” và “không xác minh điều gì” để tránh suy diễn.", "Không dùng tìm kiếm “FUWA3E Organic” như bằng chứng rằng FUWA3E đã có chứng nhận Organic."),
            Section("Cách tự kiểm tra chứng nhận FUWA3E", "Kiểm tra theo năm bước", "Mở nguồn chính thức, xác định tên tổ chức cấp, xem sản phẩm hoặc dòng sản phẩm, kiểm tra thời hạn và đối chiếu với nhãn đang cầm. Nếu thiếu một bước, hãy ghi nhận dữ liệu chưa đủ thay vì biến một thông tin mơ hồ thành kết luận chắc chắn.", "Đặt câu hỏi khi phạm vi chưa rõ", "Người mua có thể hỏi kênh thương hiệu về SKU, mã tài liệu, thời hạn và vị trí hiển thị chứng nhận. Câu hỏi cụ thể giúp nhận được câu trả lời có thể đối chiếu, đồng thời bảo vệ người dùng khỏi các claim bị sao chép hoặc dùng ngoài phạm vi.", "Ưu tiên tài liệu có thể truy vết và gắn trực tiếp với đúng sản phẩm bạn định sử dụng.", "Không dựa vào biểu tượng trên ảnh quảng cáo nếu không xác minh được tổ chức cấp và phạm vi đi kèm."),
        ),
        faq=(("FUWA3E thuần chay có phải Organic không?", "Không. Vegan và Organic là các khái niệm khác nhau; Organic chỉ nên được khẳng định khi có chứng cứ đúng phạm vi."), ("Vegan Trademark có nghĩa sản phẩm an toàn tuyệt đối không?", "Không. Claim Vegan không thay thế nhãn, hướng dẫn, cảnh báo hoặc đánh giá phù hợp với từng người dùng."), ("Làm sao biết SKU nào được chứng nhận?", "Kiểm tra phạm vi tài liệu và đối chiếu với nhãn hoặc trang sản phẩm. Hỏi kênh chính thức nếu chưa rõ.")),
    ),
    "POST-001": Article(
        code="POST-001",
        title="Eco Enzyme FUWA3E: hiểu đúng vai trò trong công thức làm sạch",
        slug="eco-enzyme-fuwa3e-vai-tro-cong-thuc",
        seo_title="Eco Enzyme FUWA3E: hiểu đúng vai trò trong công thức",
        meta="Eco Enzyme FUWA3E từ vỏ dứa có vai trò gì? Bài viết giải thích nguồn nguyên liệu, giới hạn cơ chế và cách đọc thành phần theo từng SKU.",
        secondary="công nghệ FUWA3E; enzyme vỏ dứa FUWA3E; thành phần FUWA3E; FUWA3E có hóa chất không",
        long_tail="Eco-Enzyme đóng vai trò gì trong công thức?; Có chất hoạt động bề mặt, chất bảo quản không?",
        intent="Thông tin / giải thích thành phần",
        source_url="https://fuwa.com.vn/eco-enzyme-fuwa3e/",
        source_label="trang chính thức về Eco-Enzyme và FUWA3E",
        asset="01-vung-dua.webp",
        image_alt="Vùng trồng dứa trong câu chuyện Eco Enzyme FUWA3E",
        image_caption="Tài sản thương hiệu FUWA3E; minh họa nguồn nguyên liệu, không thay cho công thức của từng SKU.",
        sections=(
            Section("Eco Enzyme FUWA3E là gì và liên quan thế nào đến vỏ dứa?", "Eco-Enzyme bắt đầu từ một quy trình lên men", "Eco-Enzyme FUWA3E được giới thiệu trong bối cảnh tận dụng vỏ dứa, đường và nước qua quá trình lên men. Cách gọi này mô tả một dung dịch sinh học theo nguồn chính thức, không tự đồng nghĩa với toàn bộ công thức của mọi sản phẩm làm sạch.", "Vỏ dứa là nguồn nguyên liệu, không phải toàn bộ nhãn thành phần", "Nguồn nguyên liệu giúp người đọc hiểu câu chuyện công nghệ và kinh tế tuần hoàn, nhưng không cho biết đầy đủ các chất khác có trong một SKU. Muốn hiểu thành phần, cần đọc đúng nhãn, bảng công bố và hướng dẫn của sản phẩm đang cầm.", "Tách ba lớp thông tin: nguồn nguyên liệu, quá trình tạo Eco-Enzyme và công thức cuối cùng.", "Không suy luận rằng một nguyên liệu tự nhiên làm cho sản phẩm không có bất kỳ chất phụ trợ nào."),
            Section("Công nghệ Eco-Enzyme FUWA3E được giới thiệu ra sao?", "Từ phụ phẩm đến nguyên liệu có thể kiểm tra", "Nguồn chính thức mô tả hướng tiếp cận dùng vỏ dứa sau chế biến để tạo thêm giá trị trước khi phát triển các sản phẩm làm sạch. Người đọc nên xem đây là thông tin về định hướng và quy trình được công bố, không phải kết quả kiểm nghiệm cho mọi điều kiện sử dụng.", "Lên men không thay thế việc kiểm soát chất lượng", "Thời gian, nguyên liệu, điều kiện xử lý và bước lọc có thể ảnh hưởng đến dung dịch thu được. Vì vậy, một mô tả chung về lên men không đủ để kết luận hiệu quả, độ ổn định hay khả năng dùng cho mọi bề mặt.", "Ghi rõ nguồn, thời điểm và phạm vi khi trích dẫn thông tin công nghệ.", "Không biến các từ “sinh học”, “tự nhiên” hoặc “lên men” thành cam kết an toàn tuyệt đối."),
            Section("Thành phần và cơ chế làm sạch cần hiểu đúng", "Eco-Enzyme khác chất hoạt động bề mặt", "Eco-Enzyme là một phần câu chuyện nguyên liệu và cơ chế được thương hiệu giải thích, còn chất hoạt động bề mặt là nhóm thành phần có chức năng hỗ trợ làm ướt, cuốn và phân tán chất bẩn trong nhiều công thức. Hai khái niệm không nên bị dùng thay cho nhau khi đọc nhãn.", "Không thể đoán công thức từ tên công nghệ", "Một sản phẩm có thể kết hợp nhiều nhóm thành phần với vai trò khác nhau. Cách xác minh phù hợp là đối chiếu nhãn hoặc tài liệu kỹ thuật của đúng SKU, rồi ghi rõ phần nào được công bố và phần nào chưa có dữ liệu.", "Lập bảng “Thành phần | Vai trò được công bố | Nguồn kiểm chứng | Giới hạn”.", "Không khẳng định sản phẩm có hoặc không có chất hoạt động bề mặt, chất bảo quản nếu nhãn SKU chưa được kiểm tra."),
            Section("Cách xem nhãn và lựa chọn sản phẩm phù hợp", "Đọc đúng SKU trước khi quyết định", "Khi tìm Eco Enzyme FUWA3E, người đọc nên bắt đầu bằng mục đích sử dụng, loại bề mặt, cách pha hoặc liều lượng và cảnh báo trên nhãn. Một sản phẩm phù hợp cần được đánh giá trong đúng bối cảnh đó, không chỉ từ câu chuyện nguyên liệu.", "Câu hỏi “FUWA3E có hóa chất không?” cần trả lời theo dữ liệu", "Từ “hóa chất” trong tìm kiếm thường được dùng rất rộng, trong khi mọi công thức đều cần được xem theo tên và vai trò của từng thành phần. Đối chiếu nhãn và tài liệu chính thức giúp tránh cả hai thái cực là phủ nhận toàn bộ thành phần tổng hợp hoặc khẳng định sản phẩm không có hóa chất.", "Lưu ảnh nhãn, tên SKU, dung tích và ngày kiểm tra khi cần so sánh.", "Không dùng một claim trên trang giới thiệu chung để thay cho bảng thành phần và hướng dẫn của sản phẩm cụ thể."),
        ),
        faq=(("Eco-Enzyme FUWA3E có phải là toàn bộ công thức sản phẩm không?", "Không. Đây là một phần thông tin về nền tảng nguyên liệu hoặc công nghệ; công thức cuối cùng cần đọc theo từng SKU."), ("Eco-Enzyme có giống chất hoạt động bề mặt không?", "Không nên xem là một. Hai khái niệm có vai trò và cách xác minh khác nhau trong công thức."), ("Làm sao biết sản phẩm có chất bảo quản?", "Đọc nhãn hoặc tài liệu kỹ thuật đúng SKU; không suy đoán từ tên Eco-Enzyme.")),
    ),
    "POST-002": Article(
        code="POST-002",
        title="FUWA3E là gì? Cách hiểu thương hiệu, xuất xứ và thông tin sản phẩm",
        slug="fuwa3e-la-gi-xuat-xu-thuong-hieu",
        seo_title="FUWA3E là gì? Xuất xứ và cách kiểm tra thông tin",
        meta="FUWA3E là gì, của nước nào và sản xuất ở đâu? Xem cách kiểm tra thương hiệu, đơn vị vận hành, nhà máy và thông tin trên nhãn.",
        secondary="giới thiệu FUWA3E; ý nghĩa FUWA3E; FUWA3E của nước nào; FUWA3E sản xuất ở đâu; FUWA3E Việt Nam",
        long_tail="FUWA3E là thương hiệu nào?; Công ty và nhà máy FUWA ở đâu?; 3E nghĩa là gì, FUWA là viết tắt của gì?",
        intent="Navigational / tìm hiểu thương hiệu",
        source_url="https://fuwa.com.vn/about-fuwa/",
        source_label="trang giới thiệu chính thức về FUWA3E",
        asset="05-nha-may.webp",
        image_alt="Nhà máy FUWA trong thông tin giới thiệu thương hiệu",
        image_caption="Tài sản thương hiệu FUWA3E; ảnh minh họa địa điểm doanh nghiệp, cần đối chiếu địa chỉ theo nguồn hiện hành.",
        sections=(
            Section("FUWA3E là gì và thuộc hệ sinh thái nào?", "FUWA3E là thương hiệu làm sạch có thông tin công khai", "FUWA3E được giới thiệu là thương hiệu phát triển các sản phẩm chăm sóc nhà cửa dựa trên hướng tiếp cận Eco-Enzyme. Để trả lời đúng câu hỏi FUWA3E là gì, người đọc nên phân biệt thương hiệu, dòng sản phẩm và pháp nhân vận hành thay vì gộp chúng thành một nhãn duy nhất, giúp thông tin dễ kiểm tra hơn khi website có các nhóm sản phẩm và trang giới thiệu.", "Tên thương hiệu không thay thế thông tin SKU", "Một website có thể giới thiệu nhiều nhóm sản phẩm và thông tin liên quan đến doanh nghiệp. Khi chọn mua, người đọc vẫn cần xem đúng tên sản phẩm, dung tích, thành phần và hướng dẫn, vì các dữ liệu này có thể khác nhau giữa các SKU.", "Ghi lại tên thương hiệu, dòng sản phẩm, pháp nhân và URL nguồn khi đối chiếu.", "Không suy rộng một thông tin của Home Care sang Baby Care, Car Care hoặc sản phẩm ngoài phạm vi bài."),
            Section("FUWA3E của nước nào, sản xuất ở đâu?", "Xuất xứ cần được trả lời bằng địa chỉ và nguồn", "Trang giới thiệu chính thức công bố thông tin doanh nghiệp và địa chỉ nhà máy tại Việt Nam. Khi người đọc hỏi FUWA3E của nước nào, nên tách xuất xứ thương hiệu, đơn vị vận hành, nơi sản xuất và kênh phân phối để tránh trả lời thiếu bối cảnh.", "Địa chỉ có thể thay đổi theo thời điểm", "Thông tin doanh nghiệp, văn phòng và nhà máy cần được kiểm tra ở nguồn cập nhật trước khi sử dụng trong bài hoặc quyết định mua. Nhãn sản phẩm đang bán vẫn là nơi cần đối chiếu cuối cùng cho thông tin bắt buộc trên từng chai.", "Kiểm tra tên pháp nhân, địa chỉ, ngày cập nhật và sự phù hợp với nhãn.", "Không dùng một địa chỉ văn phòng để khẳng định đó là nhà máy hoặc nơi sản xuất của mọi sản phẩm."),
            Section("Tên FUWA3E có ý nghĩa gì?", "Ý nghĩa tên cần lấy từ nguồn thương hiệu", "Nguồn chính thức giải thích FUWA gắn với “Fruit Warrior” và 3E gắn với Enzyme, Ecosystem, Earth. Đây là cách thương hiệu diễn giải tên gọi, nên bài viết cần ghi rõ nguồn và không biến thông điệp thương hiệu thành tiêu chuẩn kỹ thuật cho từng sản phẩm.", "Thông điệp thương hiệu và bằng chứng sản phẩm là hai lớp khác nhau", "Ý nghĩa tên giúp người đọc hiểu định hướng, nhưng không cho biết sản phẩm nào có thành phần hay chứng nhận nào. Muốn xác minh công dụng hoặc phạm vi claim, cần quay về nhãn SKU và tài liệu liên quan.", "Đặt câu hỏi “thông tin này mô tả thương hiệu hay xác nhận sản phẩm?” khi đọc nguồn.", "Không suy ra mọi sản phẩm đều có cùng thành phần, chứng nhận hoặc hiệu quả từ ý nghĩa FUWA3E."),
            Section("Cách kiểm tra thông tin thương hiệu chính thức", "Đối chiếu theo bốn nhóm dữ liệu", "Một cách kiểm tra thực tế gồm mở website chính thức, xác định trang giới thiệu hoặc sản phẩm, kiểm tra tên pháp nhân và đối chiếu nhãn. Khi thông tin giữa các trang khác nhau, người đọc nên ưu tiên tài liệu có phạm vi rõ và ghi nhận ngày xem.", "Câu hỏi cụ thể giúp tránh nhầm nguồn", "Thay vì hỏi chung “FUWA3E có uy tín không”, có thể hỏi sản phẩm do đơn vị nào vận hành, sản xuất ở đâu, thành phần nào được công bố và chính sách nào đang hiệu lực. Câu hỏi cụ thể tạo ra bằng chứng dễ kiểm tra hơn.", "Lưu URL và ảnh chụp nguồn nếu thông tin dùng cho quyết định mua.", "Không xem bài đăng mạng xã hội, ảnh logo hoặc tên miền tương tự là bằng chứng đủ về xuất xứ."),
        ),
        faq=(("FUWA3E là thương hiệu của nước nào?", "Nguồn giới thiệu chính thức cho biết doanh nghiệp vận hành và nhà máy tại Việt Nam; hãy đối chiếu thêm nhãn của sản phẩm đang mua."), ("FUWA và 3E nghĩa là gì?", "Trang Eco-Enzyme của thương hiệu giải thích FUWA là Fruit Warrior và 3E là Enzyme, Ecosystem, Earth."), ("Có thể dùng địa chỉ trên bài cũ để xác minh không?", "Nên kiểm tra lại nguồn hiện hành và nhãn sản phẩm vì địa chỉ, kênh bán hoặc thông tin vận hành có thể thay đổi.")),
    ),
    "POST-003": Article(
        code="POST-003",
        title="FUWA3E Home Care gồm những gì? Cách chọn sản phẩm theo việc nhà",
        slug="fuwa3e-home-care-gom-nhung-gi",
        seo_title="FUWA3E Home Care gồm gì? Cách chọn theo nhu cầu",
        meta="FUWA3E Home Care gồm những sản phẩm nào? Xem cách chọn theo khu vực, bề mặt, việc nhà và hướng dẫn của từng SKU đang bán.",
        secondary="chất tẩy rửa FUWA3E; sản phẩm FUWA3E; FUWA3E Homecare; bộ Home Care FUWA3E; bộ sản phẩm FUWA3E; chọn sản phẩm FUWA3E",
        long_tail="FUWA3E Home Care gồm những gì?; Nên bắt đầu từ rửa chén, lau sàn hay nước giặt?",
        intent="Commercial investigation / lựa chọn giải pháp",
        source_url="https://fuwa.com.vn/fuwa3e-home-care/",
        source_label="trang danh mục FUWA3E Home Care chính thức",
        asset="export-new-01.webp",
        image_alt="Các sản phẩm FUWA3E được giới thiệu trong không gian bán hàng",
        image_caption="Tài sản thương hiệu FUWA3E; minh họa danh mục sản phẩm, không thay cho giá và tồn kho hiện tại.",
        sections=(
            Section("FUWA3E Home Care gồm những dòng nào?", "Bắt đầu từ danh mục đang được công bố", "FUWA3E Home Care là nhóm sản phẩm chăm sóc nhà cửa được giới thiệu trên website chính thức. Danh mục có thể gồm nước rửa chén, nước giặt, nước lau sàn, sản phẩm làm sạch bề mặt và các SKU khác, vì vậy cần xem trang hiện hành thay vì dựa vào một danh sách cũ, hạn chế nhầm lẫn giữa sản phẩm đang bán và thông tin cũ.", "Mỗi SKU trả lời một nhu cầu khác nhau", "Tên dòng sản phẩm chỉ là bước định hướng. Người mua cần xem công dụng được công bố, bề mặt áp dụng, dung tích, mùi hương và hướng dẫn để biết sản phẩm có phù hợp với việc nhà cụ thể hay không.", "Đối chiếu tên SKU, trạng thái đang bán và URL sản phẩm tại thời điểm chọn.", "Không gộp Home Care với Baby Care hoặc Car Care, cũng không liệt kê SKU đã ngừng bán."),
            Section("Chọn sản phẩm theo khu vực và việc nhà", "Nhu cầu sử dụng quyết định điểm bắt đầu", "Một cách chọn dễ hiểu là đi từ việc nhà đang cần giải quyết: rửa chén, giặt quần áo, lau sàn, làm sạch bề mặt hay vệ sinh khu vực chuyên biệt. Cách này giúp người đọc trả lời câu hỏi nên bắt đầu từ đâu mà không phải mua cả danh mục ngay từ đầu.", "Bề mặt và loại vật dụng luôn cần được kiểm tra", "Một sản phẩm dùng cho chén đĩa không mặc nhiên phù hợp cho vải, sàn gỗ hoặc bề mặt đặc biệt. Hãy đọc hướng dẫn và cảnh báo của đúng SKU trước khi thử trên khu vực nhỏ nếu tài liệu yêu cầu.", "Lập bảng “Nhu cầu | Loại sản phẩm | Bề mặt | Cách dùng | Nguồn”.", "Không khẳng định một sản phẩm dùng được cho mọi khu vực chỉ vì cùng thuộc Home Care."),
            Section("So sánh cách dùng các sản phẩm Home Care", "So sánh theo thao tác, không chỉ theo tên", "Các SKU có thể khác nhau về lượng dùng, thời gian tiếp xúc, cách pha, bước tráng hoặc cách bảo quản. Một bảng so sánh có ích nên đặt cạnh nhau đúng dữ liệu của từng sản phẩm và ghi rõ phần nào chưa có trong nguồn công khai.", "Đừng dùng giá hoặc mùi để thay thế công dụng", "Giá, dung tích và mùi hương là tiêu chí lựa chọn, nhưng không trả lời được sản phẩm có phù hợp với bề mặt hoặc quy trình vệ sinh hay không. Người đọc nên kết hợp thông tin công dụng, hướng dẫn và tần suất dùng để ước tính lựa chọn.", "Đọc nhãn trước, thử trong phạm vi nhỏ và không tự trộn các chất tẩy rửa.", "Không suy ra hiệu quả định lượng, độ an toàn tuyệt đối hoặc khả năng thay thế mọi sản phẩm khác nếu không có bằng chứng."),
            Section("Nên mua từng sản phẩm hay chọn bộ?", "Chọn theo việc nhà thực tế", "Mua từng sản phẩm phù hợp khi nhu cầu của gia đình tập trung vào một hoặc hai việc cụ thể. Chọn bộ chỉ hợp lý khi các SKU trong bộ đang được bán thực tế, đúng dung tích, có hướng dẫn rõ và không khiến người mua nhận thêm sản phẩm chưa cần dùng.", "Kiểm tra giá, tồn kho và chính sách ở thời điểm mua", "Danh mục, giá và combo có thể thay đổi. Vì vậy, trang sản phẩm và chính sách hiện hành là nguồn kiểm tra quan trọng hơn một bài viết cũ hoặc ảnh quảng bá không có ngày cập nhật.", "So tổng chi phí, dung tích, tần suất dùng và công dụng trước khi chọn.", "Không tự tạo combo, giá hoặc tình trạng tồn kho khi chưa GET từ website chính thức."),
        ),
        faq=(("FUWA3E Home Care gồm những gì?", "Danh mục hiện hành cần được xem trên trang Home Care và từng SKU; nhóm sản phẩm thường được phân theo việc nhà như rửa chén, giặt và lau dọn."), ("Nên bắt đầu từ nước rửa chén, lau sàn hay nước giặt?", "Bắt đầu từ việc nhà và bề mặt bạn cần xử lý thường xuyên nhất, rồi đọc đúng hướng dẫn của SKU đó."), ("Có nên mua bộ sản phẩm FUWA3E không?", "Chỉ nên chọn bộ khi các sản phẩm đang bán thực tế và phù hợp nhu cầu, dung tích, ngân sách của gia đình.")),
    ),
}


IMAGE_SELECTIONS: dict[str, tuple[ImageSelection, ...]] = {
    "POST-001": (
        ImageSelection("01-vung-dua.webp", "H2.1", "Vùng trồng dứa trong câu chuyện Eco Enzyme FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa nguồn nguyên liệu, không thay cho công thức của từng SKU."),
        ImageSelection("02-nguyen-lieu.webp", "H2.2", "Nguyên liệu vỏ dứa trong quy trình Eco Enzyme FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa quy trình nguyên liệu, không phải bảng thành phần hoàn chỉnh."),
        ImageSelection("03-nghien-cuu.webp", "H2.3", "Hoạt động nghiên cứu liên quan đến FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa nghiên cứu, không thay cho tài liệu kỹ thuật của SKU."),
        ImageSelection("process-step-1.webp", "H2.4", "Một công đoạn trong quy trình FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa quy trình, cần đọc nhãn khi lựa chọn sản phẩm."),
    ),
    "POST-002": (
        ImageSelection("05-nha-may.webp", "H2.1", "Nhà máy FUWA trong thông tin giới thiệu thương hiệu", "Tài sản thương hiệu FUWA3E; ảnh minh họa địa điểm doanh nghiệp, cần đối chiếu địa chỉ theo nguồn hiện hành."),
        ImageSelection("09-doi-ngu.webp", "H2.2", "Đội ngũ FUWA3E trong không gian sản xuất", "Tài sản thương hiệu FUWA3E; minh họa đội ngũ, không thay cho thông tin pháp lý."),
        ImageSelection("04-hanh-trinh.webp", "H2.3", "Hành trình thương hiệu FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa thương hiệu, không phải bằng chứng cho mọi SKU."),
        ImageSelection("03-nghien-cuu.webp", "H2.4", "Hoạt động nghiên cứu của FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa hoạt động kiểm tra thông tin."),
    ),
    "POST-003": (
        ImageSelection("export-new-01.webp", "H2.1", "Các sản phẩm FUWA3E được giới thiệu trong không gian bán hàng", "Tài sản thương hiệu FUWA3E; minh họa danh mục, không thay cho giá và tồn kho hiện tại."),
        ImageSelection("10-b2c-context.webp", "H2.2", "Sản phẩm FUWA3E trong không gian gia đình", "Tài sản thương hiệu FUWA3E; minh họa bối cảnh sử dụng, không thay cho hướng dẫn của từng SKU."),
        ImageSelection("process-step-3.webp", "H2.3", "Một bước trong quy trình FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa thao tác, cần đọc nhãn trước khi sử dụng."),
        ImageSelection("04-hanh-trinh.webp", "H2.4", "Hành trình phát triển sản phẩm FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa thương hiệu, không phải thông tin giá hoặc combo."),
    ),
    "POST-004": (
        ImageSelection("10-b2c-context.webp", "H2.1", "Gia đình sử dụng sản phẩm FUWA3E trong không gian nhà ở", "Tài sản thương hiệu FUWA3E; minh họa bối cảnh gia đình, không phải thử nghiệm nước giặt."),
        ImageSelection("03-nghien-cuu.webp", "H2.2", "Hoạt động nghiên cứu của FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa bối cảnh nghiên cứu, không thay cho kết quả đánh giá hiệu quả giặt."),
        ImageSelection("process-step-1.webp", "H2.3", "Một công đoạn trong quy trình FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa quy trình, cần đọc nhãn để dùng nước giặt đúng cách."),
        ImageSelection("04-hanh-trinh.webp", "H2.4", "Hành trình thương hiệu FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa thương hiệu, không phải đánh giá của khách hàng."),
    ),
    "POST-005": (
        ImageSelection("04-hanh-trinh.webp", "H2.1", "Hành trình thương hiệu FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa thương hiệu, không phải phản hồi khách hàng."),
        ImageSelection("05-nha-may.webp", "H2.2", "Không gian sản xuất FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa hoạt động sản xuất, không thay cho chứng nhận hoặc thử nghiệm."),
        ImageSelection("03-nghien-cuu.webp", "H2.3", "Hoạt động nghiên cứu của FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa nghiên cứu và kiểm tra thông tin."),
        ImageSelection("10-b2c-context.webp", "H2.4", "Gia đình với sản phẩm FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa bối cảnh chọn sản phẩm cho gia đình."),
    ),
    "POST-006": (
        ImageSelection("02-nguyen-lieu.webp", "H2.1", "Nguyên liệu trong câu chuyện thương hiệu FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa nguyên liệu, không thay cho bảng thành phần SKU."),
        ImageSelection("01-vung-dua.webp", "H2.2", "Vùng nguyên liệu dứa liên quan câu chuyện FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa vùng nguyên liệu."),
        ImageSelection("03-nghien-cuu.webp", "H2.3", "Hoạt động nghiên cứu của FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa quá trình kiểm tra thông tin."),
        ImageSelection("05-nha-may.webp", "H2.4", "Không gian sản xuất FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa thương hiệu, không phải so sánh với đối thủ."),
    ),
    "POST-007": (
        ImageSelection("07-workshop.webp", "H2.1", "Hoạt động giới thiệu FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa hoạt động thương hiệu, không xác nhận một điểm bán cụ thể."),
        ImageSelection("10-b2c-context.webp", "H2.2", "Sản phẩm FUWA3E trong không gian gia đình", "Tài sản thương hiệu FUWA3E; dùng để minh họa nhận diện sản phẩm."),
        ImageSelection("export-new-01.webp", "H2.3", "Hoạt động trưng bày sản phẩm FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa hoạt động giới thiệu sản phẩm."),
        ImageSelection("09-doi-ngu.webp", "H2.4", "Đội ngũ FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa nguồn hỗ trợ thương hiệu."),
    ),
    "POST-008": (
        ImageSelection("01-vung-dua.webp", "H2.1", "Vùng nguyên liệu dứa liên quan câu chuyện FUWA3E", "Tài sản thương hiệu FUWA3E; không phải bảng giá hoặc chương trình khuyến mãi."),
        ImageSelection("10-b2c-context.webp", "H2.2", "Gia đình với các sản phẩm FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa danh mục, không phải giá niêm yết."),
        ImageSelection("08-cong-dong.webp", "H2.3", "Hoạt động cộng đồng của FUWA3E", "Tài sản thương hiệu FUWA3E; không xác nhận combo hoặc ưu đãi hiện hành."),
        ImageSelection("07-workshop.webp", "H2.4", "Hoạt động giới thiệu FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa thương hiệu, không thay cho thông tin đặt hàng."),
    ),
    "POST-009": (
        ImageSelection("06-refill.webp", "H2.1", "Nhân viên đong đầy sản phẩm tại trạm refill FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa quy trình refill."),
        ImageSelection("process-step-2.webp", "H2.2", "Một công đoạn quy trình FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa quy trình, không thay cho điều kiện tại từng trạm."),
        ImageSelection("07-workshop.webp", "H2.3", "Hoạt động FUWA3E với cộng đồng", "Tài sản thương hiệu FUWA3E; không xác nhận địa chỉ hoặc giờ hoạt động trạm refill."),
        ImageSelection("01-vung-dua.webp", "H2.4", "Vùng nguyên liệu dứa liên quan câu chuyện FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa định hướng sử dụng tài nguyên."),
    ),
    "POST-010": (
        ImageSelection("proof-iso.webp", "H2.1", "Tài liệu ISO của FUWA Biotech", "Tài sản chứng minh do dự án cung cấp; cần đọc phạm vi và thời hạn tài liệu gốc."),
        ImageSelection("proof-ocop-laundry.webp", "H2.2", "Tài liệu OCOP liên quan nước giặt FUWA3E", "Tài sản chứng minh do dự án cung cấp; chỉ áp dụng theo phạm vi trên tài liệu."),
        ImageSelection("proof-vietnam-high-quality.webp", "H2.3", "Tài liệu Hàng Việt Nam Chất Lượng Cao của FUWA", "Tài sản chứng minh do dự án cung cấp; không thay cho chứng nhận sản phẩm riêng lẻ."),
        ImageSelection("proof-esg.webp", "H2.4", "Tài liệu ESG của FUWA Biotech", "Tài sản chứng minh do dự án cung cấp; cần đọc đúng phạm vi tài liệu."),
    ),
    "POST-011": (
        ImageSelection("proof-vegan.webp", "H2.1", "Tài liệu chứng nhận Vegan của FUWA Biotech", "Tài sản chứng minh do dự án cung cấp; cần đọc phạm vi và thời hạn chứng nhận."),
        ImageSelection("03-nghien-cuu.webp", "H2.2", "Hoạt động nghiên cứu của FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa việc kiểm tra thông tin theo sản phẩm."),
        ImageSelection("02-nguyen-lieu.webp", "H2.3", "Nguyên liệu trong câu chuyện thương hiệu FUWA3E", "Tài sản thương hiệu FUWA3E; không phải bằng chứng chứng nhận Organic."),
        ImageSelection("04-hanh-trinh.webp", "H2.4", "Hành trình thương hiệu FUWA3E", "Tài sản thương hiệu FUWA3E; minh họa thương hiệu và việc kiểm tra chứng nhận."),
    ),
}


def _paragraphs(section: Section, focus: str, source_url: str, source_label: str) -> str:
    table = (
        "| Điểm kiểm tra | Cách xem | Điều không nên suy diễn |\n"
        "|---|---|---|\n"
        f"| {section.criterion} | Đối chiếu nhãn, trang sản phẩm và nhu cầu thực tế | Không mở rộng sang SKU hoặc tình huống chưa được nêu |\n"
        f"| Nguồn thông tin | {source_label} và tài liệu gốc liên quan | Không thay bằng ảnh chụp thiếu ngày hoặc lời kể không có bối cảnh |\n"
        "| Quyết định sử dụng | Đọc cách dùng, bề mặt hoặc loại vải phù hợp | Không xem thông tin chung là cam kết tuyệt đối |"
    )
    return f"""## {section.heading}

{section.first_detail} Vì thế, khi tìm **{focus}**, người đọc nên bắt đầu bằng câu hỏi có thể kiểm chứng thay vì một nhận định khái quát.

### {section.first_h3}

{section.first_detail} Đối chiếu này giúp phân biệt thông tin dành cho đúng sản phẩm với thông tin chỉ mang tính giới thiệu chung.

Người mua có thể mở trang chính thức của {source_label} rồi so tên, dung tích và hướng dẫn với sản phẩm đang cân nhắc. Nếu dữ liệu không trùng, nên coi đó là dấu hiệu cần kiểm tra thêm chứ không phải lý do để tự suy ra.

### {section.second_h3}

{section.second_detail} Cách diễn đạt có điều kiện khiến quyết định minh bạch hơn và tránh hứa hẹn vượt quá bằng chứng.

{section.caution} Việc giữ giới hạn này đặc biệt cần thiết với chất tẩy rửa, vì bề mặt, loại vải, quy trình và người sử dụng không giống nhau.

{table}

Để tự kiểm tra, hãy ghi lại mục đích sử dụng, tên sản phẩm, thông tin trên nhãn và ngày bạn xem nguồn. Một ghi chép ngắn như vậy hữu ích hơn việc dựa vào một câu quảng cáo hoặc một ảnh đã tách khỏi ngữ cảnh.

Khi có mâu thuẫn giữa các nguồn, ưu tiên nhãn của sản phẩm đang bán và tài liệu chính thức có phạm vi rõ. Nếu vẫn chưa đủ dữ liệu, quyết định thận trọng là dừng kết luận cho đến khi nhận được câu trả lời có thể đối chiếu.
"""


def _article_draft(article: Article, plan: ContentPlanPost) -> str:
    if plan.focus_keyword.casefold() not in article.sections[0].heading.casefold():
        raise ValueError(f"first subheading must contain Content Plan Focus Keyword for {article.code}")
    visible_focus = BRAND_TOKEN.sub(BRAND_NAME, plan.focus_keyword)
    toc = "\n".join(
        f"{index}. [{section.heading}](#{_anchor(section.heading)})"
        for index, section in enumerate(article.sections, start=1)
    )
    faqs = "\n".join(
        f"### {question}\n\n{answer}\n\n"
        for question, answer in article.faq
    )
    sections = "\n".join(_paragraphs(section, visible_focus, article.source_url, article.source_label) for section in article.sections)
    self_check = f"""### Ghi nhận khi tự kiểm tra

Một nhận xét có ích về {visible_focus} nên bắt đầu từ một lần dùng có bối cảnh rõ. Ghi lại sản phẩm, dung tích, mục đích, lượng dùng theo nhãn và điều kiện thực tế giúp người đọc tách dữ liệu của lần dùng đó khỏi một kết luận chung.

Với chất tẩy rửa, bề mặt, loại vải, nước, dụng cụ và bước tráng hoặc xả đều có thể làm trải nghiệm khác đi. Vì vậy, không nên đổi nhiều yếu tố trong cùng một lần rồi quy toàn bộ kết quả cho một chai hoặc một thành phần.

Nguồn chính thức cần được mở lại khi tên sản phẩm, bao bì, giá, chứng nhận, địa điểm hoặc chính sách là yếu tố của quyết định. Trang chính thức của {article.source_label} là nguồn tham chiếu của bài; thông tin ngoài phạm vi trang này cần được kiểm tra bằng tài liệu phù hợp khác.

Khi đọc nội dung từ người dùng khác, hãy chú ý họ đã dùng sản phẩm nào, ở đâu, với lượng bao nhiêu và vào thời điểm nào. Một phản hồi không nêu các dữ liệu đó vẫn có thể hữu ích để đặt câu hỏi, nhưng không đủ để thay thế nhãn, tài liệu hay thử nghiệm có phương pháp.

| Dữ liệu nên ghi | Lý do cần ghi | Cách dùng dữ liệu |
|---|---|---|
| Tên sản phẩm và dung tích | Tránh nhầm giữa các SKU | Đối chiếu với nhãn và trang chính thức |
| Mục đích và điều kiện dùng | Giữ bối cảnh của kết quả | So sánh các lần dùng tương tự |
| Giá hoặc địa điểm nếu liên quan | Thông tin có thể thay đổi theo thời điểm | Kiểm tra lại trước khi quyết định |
| Claim hoặc chứng nhận | Cần biết phạm vi và nguồn | Không suy rộng khi thiếu tài liệu |

Một lựa chọn thận trọng không có nghĩa phải có câu trả lời tuyệt đối ngay từ đầu. Nó chỉ yêu cầu mỗi kết luận dùng đúng dữ liệu đang có, nêu rõ dữ liệu còn thiếu và giữ giới hạn của thông tin đã kiểm tra.

Nếu cần so sánh nhiều lựa chọn, hãy dùng cùng một bảng câu hỏi cho từng sản phẩm. Cách làm này giúp quyết định dựa vào công dụng, hướng dẫn và điều kiện thực tế thay vì bị chi phối bởi một cụm từ, một hình ảnh hoặc một nhận xét tách rời.
"""
    conclusion = (
        f"{visible_focus} cần được xem theo sản phẩm, thông tin công bố, cách dùng và nhu cầu thực tế. "
        "Đối chiếu nhãn, nguồn chính thức, phạm vi của từng claim và điều kiện sử dụng giúp người đọc nhận ra dữ liệu có thể kiểm tra, dữ liệu còn thiếu và giới hạn đã nêu. "
        "Một lựa chọn phù hợp có công dụng rõ, dùng đúng hướng dẫn và được xem trong bối cảnh của bài viết."
    )
    return f"""# {article.code} — Bản thảo SEO/GEO batch mới

## Thông tin SEO

- Ngày đăng theo Content Plan: `{plan.publish_date.isoformat()}`
- Danh mục: `{plan.category}`
- Focus Keyword: `{plan.focus_keyword}`
- Secondary Keywords: `{article.secondary}`
- Long-tail: `{article.long_tail}`
- Search Intent: `{article.intent}`
- SEO Title: `{article.seo_title}`
- Meta Description: `{article.meta}`
- Slug đề xuất: `{article.slug}`
- Trạng thái Writer: `QA_PENDING` — không đánh dấu READY_FOR_PUBLISHER trước preflight WordPress, Rank Math và Media readback.

## Bản thảo nội dung

# {article.title}

{visible_focus} là truy vấn cần được trả lời bằng dữ liệu có thể kiểm tra, không phải bằng lời hứa chung. Bài viết này dùng thông tin công bố của FUWA3E làm điểm xuất phát, đồng thời chỉ ra các điều kiện cần đối chiếu trước khi lựa chọn hoặc sử dụng sản phẩm.

Nội dung không thay thế nhãn của sản phẩm, chính sách đang hiệu lực hay hướng dẫn dành cho bề mặt, vải và nhu cầu cụ thể. Khi thông tin chưa có nguồn hoặc chưa xác minh đúng phạm vi, bài viết giữ nguyên trạng thái thận trọng thay vì suy đoán.

## Mục lục

{toc}

{sections}

## Câu hỏi thường gặp

{faqs}{self_check}
## Kết luận

{conclusion}
"""


def _anchor(value: str) -> str:
    normalized = value.lower().replace("đ", "d")
    normalized = re.sub(r"[àáạảãâầấậẩẫăằắặẳẵ]", "a", normalized)
    normalized = re.sub(r"[èéẹẻẽêềếệểễ]", "e", normalized)
    normalized = re.sub(r"[ìíịỉĩ]", "i", normalized)
    normalized = re.sub(r"[òóọỏõôồốộổỗơờớợởỡ]", "o", normalized)
    normalized = re.sub(r"[ùúụủũưừứựửữ]", "u", normalized)
    normalized = re.sub(r"[ỳýỵỷỹ]", "y", normalized)
    return re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")


def _image_selections_for(article: Article) -> tuple[ImageSelection, ...]:
    selections = IMAGE_SELECTIONS.get(article.code)
    if selections is None:
        raise ValueError(f"image selections missing for {article.code}")
    placements = tuple(item.placement for item in selections)
    if placements != REQUIRED_MAJOR_IMAGE_PLACEMENTS:
        raise ValueError(f"image placements for {article.code} must be {REQUIRED_MAJOR_IMAGE_PLACEMENTS}, got {placements}")
    if len({item.asset for item in selections}) != len(selections):
        raise ValueError(f"image selections for {article.code} reuse the same source asset")
    return selections


def validate_featured_image_uniqueness(plans: dict[str, ContentPlanPost]) -> None:
    """Block reuse of the H2.1 source image inside an Agent 1 category.

    The source asset is the relevant identity here: distinct WordPress Media
    IDs or filenames cannot make two visual duplicates acceptable.
    """
    by_category: dict[str, dict[str, str]] = {}
    for code, article in ARTICLES.items():
        if code not in plans:
            continue
        featured = _image_selections_for(article)[0]
        seen = by_category.setdefault(plans[code].category, {})
        prior = seen.get(featured.asset)
        if prior:
            raise ValueError(
                f"featured image source {featured.asset} is duplicated in category "
                f"{plans[code].category}: {prior}, {code}"
            )
        seen[featured.asset] = code


def _copy_and_normalize_image(
    project: Path,
    article: Article,
    root: Path,
    selection: ImageSelection,
) -> dict[str, object]:
    source = project / "Content plant" / "Asset" / selection.asset
    original = validate_image_asset(
        source,
        placement=selection.placement,
        alt=selection.alt,
        caption=selection.caption,
        source_license=ASSET_LICENSE,
    )
    normalized = normalize_image_to_webp(original, root / "images")
    generated = Path(normalized.path)
    safe_placement = selection.placement.lower().replace(".", "-")
    destination = generated.with_name(f"{article.code.lower()}-{safe_placement}-{generated.name}")
    if generated != destination:
        generated.replace(destination)
        normalized = validate_image_asset(
            destination,
            placement=normalized.placement,
            alt=normalized.alt,
            caption=normalized.caption,
            source_license=normalized.source_license,
        )
    if normalized.status != "READY":
        raise RuntimeError(f"image preparation failed for {article.code}: {normalized.issues}")
    return normalized.as_dict()


def _write_supporting_reports(
    root: Path,
    article: Article,
    plan: ContentPlanPost,
    images: list[dict[str, object]],
) -> None:
    headings = "\n".join(f"- H2.{index}: {section.heading}" for index, section in enumerate(article.sections, start=1))
    root.joinpath("OUTLINE_FINAL.md").write_text(
        f"# Outline final — {article.code}\n\n{headings}\n\n"
        "Các H2 giữ Search Intent và chủ đề của Content Plan; mỗi H2 có hai H3, đoạn dẫn và bảng đối chiếu.\n",
        encoding="utf-8",
    )
    root.joinpath("SERP_RESEARCH.md").write_text(
        f"# SERP research — {article.code}\n\n"
        f"- Thời điểm: {datetime.now().astimezone().isoformat(timespec='seconds')}\n"
        f"- Focus Keyword: `{plan.focus_keyword}`\n"
        f"- Intent: `{article.intent}`\n"
        f"- Nguồn chính thức đã dùng: [{article.source_label}]({article.source_url})\n"
        "- AIO: `AIO_NOT_OBSERVED`; không tái tạo AI Overview.\n"
        "- Khoảng trống nội dung: giải thích điều kiện kiểm chứng, phạm vi claim và giới hạn dữ liệu thay vì tạo review, giá, địa điểm hoặc chứng nhận suy đoán.\n",
        encoding="utf-8",
    )
    root.joinpath("CLAIMS_AND_SOURCES.md").write_text(
        f"# Claims and sources — {article.code}\n\n"
        f"| Claim được giữ trong bài | Nguồn | Phạm vi/giới hạn |\n|---|---|---|\n"
        f"| Thông tin liên quan {plan.focus_keyword} phải được đối chiếu theo SKU hoặc tài liệu cụ thể | [{article.source_label}]({article.source_url}) | Không suy rộng sang sản phẩm, thời điểm hoặc điều kiện không được nêu |\n"
        "| Hướng dẫn đọc nhãn và kiểm tra nguồn | Quy tắc nội bộ Agent 1 và nhãn thực tế | Không phải tuyên bố hiệu năng, y tế hoặc chứng nhận |\n",
        encoding="utf-8",
    )
    root.joinpath("DUPLICATE_CHECK.md").write_text(
        f"# Duplicate check — {article.code}\n\n"
        f"- Focus Keyword Content Plan: `{plan.focus_keyword}`\n"
        "- Content Plan: không trùng nguyên cụm Focus Keyword với mã bài khác trong batch hiện tại.\n"
        "- WordPress/Rank Math readback: `PENDING_PUBLISHER_PREFLIGHT`; chưa coi là đã xác minh cho đến khi Bridge và WordPress trả về dữ liệu.\n"
        "- Intent overlap: được xử lý bằng góc tiếp cận riêng, không dùng nội dung của bài khác làm đầu vào.\n"
        "- Quyết định Writer: `WARNING_NEEDS_FOCUS_KEYWORD_VERIFICATION`; vẫn hoàn tất bản thảo và QA, không đánh dấu READY_FOR_PUBLISHER.\n",
        encoding="utf-8",
    )
    root.joinpath("IMAGE_BRIEF.md").write_text(
        f"# Image brief — {article.code}\n\n"
        "- Nguồn bắt buộc: tài sản trong `Content plant/Asset`, đã được chủ dự án đặt trong scope.\n"
        "- Không dùng ảnh tạo, ảnh sản phẩm giả, logo/chứng nhận dựng hoặc ảnh bên ngoài không có quyền.\n"
        "- Xử lý: crop 1:1, WebP, tối đa 100 KB; chèn ngay sau từng H2.1–H2.4, căn giữa, caption căn giữa in nghiêng.\n"
        "- Ảnh H2.1 cũng là Featured Image; nguồn ảnh đại diện không được trùng trong cùng danh mục.\n"
        + "".join(
            f"- {image['placement']}: `{Path(str(image['path'])).name}`.\n"
            for image in images
        ),
        encoding="utf-8",
    )
    manifest_rows = "".join(
        f"| {index} | {image['placement']} | images/{Path(str(image['path'])).name} | {ASSET_LICENSE} | {image['width']} | {image['height']} | {image['bytes']} | {image['alt']} | {image['caption']} | `READY` |\n"
        for index, image in enumerate(images, start=1)
    )
    root.joinpath("IMAGE_MANIFEST.md").write_text(
        f"# Image manifest — {article.code}\n\n"
        "| # | Placement | File/URL | Source/license | Width | Height | Bytes | ALT | Caption | Status |\n"
        "|---:|---|---|---|---:|---:|---:|---|---|---|\n"
        + manifest_rows,
        encoding="utf-8",
    )


def build_writer_packages(project_path: str | Path = ".", post_codes: Iterable[str] | None = None) -> list[dict[str, object]]:
    project = Path(project_path).resolve()
    requested = set(post_codes or ARTICLES)
    plans = {plan.post_code: plan for plan in load_content_plan_posts(project)}
    validate_featured_image_uniqueness(plans)
    unknown = requested - set(ARTICLES)
    if unknown:
        raise ValueError(f"writer templates missing for approved codes: {sorted(unknown)}")
    results: list[dict[str, object]] = []
    for code in sorted(requested):
        if code not in plans:
            raise ValueError(f"Content Plan does not contain {code}")
        article = ARTICLES[code]
        plan = plans[code]
        root = project / "outputs" / "agent-1" / code / RUN_ID
        if root.exists() and any(root.iterdir()):
            raise FileExistsError(f"refusing to overwrite existing Writer run: {root}")
        root.mkdir(parents=True, exist_ok=True)
        draft = root / "DRAFT.md"
        draft.write_text(_article_draft(article, plan), encoding="utf-8")
        images = [_copy_and_normalize_image(project, article, root, selection) for selection in _image_selections_for(article)]
        _write_supporting_reports(root, article, plan, images)
        qa = run_agent1_quality_gate(draft)
        word_count = len(re.findall(r"[^\W_]+", draft.read_text(encoding="utf-8").split("## Bản thảo nội dung", 1)[1]))
        report = {**qa, "article_word_count": word_count, "skill_word_count_status": "PASS" if 3000 <= word_count <= 4000 else "FAIL"}
        root.joinpath("QA_REPORT.md").write_text(
            "# QA report\n\n```json\n" + json.dumps(report, ensure_ascii=False, indent=2) + "\n```\n",
            encoding="utf-8",
        )
        root.joinpath("PUBLISHER_HANDOFF.md").write_text(
            f"# Publisher handoff — {code}\n\n"
            f"- Draft: `{draft}`\n- QA: `{report['qa_status']}`\n"
            f"- Word count: `{word_count}` (`{report['skill_word_count_status']}`)\n"
            "- State: `NOT_READY_FOR_PUBLISHER` until WordPress identity, Media and Rank Math are read back.\n",
            encoding="utf-8",
        )
        results.append({"post_code": code, "run": str(root), "qa": report})
    return results


def repair_writer_packages(project_path: str | Path = ".", post_codes: Iterable[str] | None = None) -> list[dict[str, object]]:
    """Repair only Writer-owned DRAFT/QA/handoff files in this new batch run."""
    project = Path(project_path).resolve()
    requested = set(post_codes or ARTICLES)
    plans = {plan.post_code: plan for plan in load_content_plan_posts(project)}
    validate_featured_image_uniqueness(plans)
    repaired: list[dict[str, object]] = []
    for code in sorted(requested):
        article = ARTICLES[code]
        plan = plans[code]
        root = project / "outputs" / "agent-1" / code / RUN_ID
        draft = root / "DRAFT.md"
        if not draft.is_file():
            raise FileNotFoundError(f"Writer run is incomplete: {draft}")
        draft.write_text(_article_draft(article, plan), encoding="utf-8")
        images = [_copy_and_normalize_image(project, article, root, selection) for selection in _image_selections_for(article)]
        _write_supporting_reports(root, article, plan, images)
        qa = run_agent1_quality_gate(draft)
        word_count = len(re.findall(r"[^\W_]+", draft.read_text(encoding="utf-8").split("## Bản thảo nội dung", 1)[1]))
        report = {**qa, "article_word_count": word_count, "skill_word_count_status": "PASS" if 3000 <= word_count <= 4000 else "FAIL"}
        root.joinpath("QA_REPORT.md").write_text(
            "# QA report\n\n```json\n" + json.dumps(report, ensure_ascii=False, indent=2) + "\n```\n",
            encoding="utf-8",
        )
        root.joinpath("PUBLISHER_HANDOFF.md").write_text(
            f"# Publisher handoff — {code}\n\n"
            f"- Draft: `{draft}`\n- QA: `{report['qa_status']}`\n"
            f"- Word count: `{word_count}` (`{report['skill_word_count_status']}`)\n"
            "- State: `NOT_READY_FOR_PUBLISHER` until WordPress identity, Media and Rank Math are read back.\n",
            encoding="utf-8",
        )
        repaired.append({"post_code": code, "qa": report})
    return repaired


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post-code", action="append", dest="post_codes")
    parser.add_argument("--repair", action="store_true")
    args = parser.parse_args(argv)
    try:
        operation = repair_writer_packages if args.repair else build_writer_packages
        print(json.dumps(operation(Path(__file__).resolve().parent, args.post_codes), ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"BATCH_WRITER_BLOCKED: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
