"""Phase 1 research engine: snapshot, SERP/AIO, competitor, intent and GAP."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Iterable
from urllib.parse import urlparse

from .budget import BudgetExceeded, BudgetLedger
from .config import Settings
from .models import (
    AiOverviewSnapshot,
    ArticleInput,
    CompetitorObservation,
    CoverageStatus,
    Evidence,
    Gap,
    GapCell,
    IntentResult,
    ObservationStatus,
    PageSnapshot,
    Provenance,
    ResearchReport,
    SerpSnapshot,
    utc_now,
)
from .providers import AiOverviewProvider, ContentFetcher, ProviderError, SerpProvider
from .security import sha256_text


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()


def _text(snapshot: PageSnapshot) -> str:
    parts = [snapshot.title or "", snapshot.meta_description or "", *snapshot.headings]
    parts.extend(section.text for section in snapshot.sections)
    return _norm(" ".join(parts))


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", _norm(value).encode("ascii", "ignore").decode("ascii")).strip("-") or "topic"


_TOPIC_NOISE_PATTERNS = (
    "có thể bạn quan tâm",
    "co the ban quan tam",
    "thông tin chi tiết",
    "thong tin chi tiet",
    "sản phẩm, combo liên quan",
    "san pham, combo lien quan",
    "sản phẩm đã xem",
    "san pham da xem",
    "tìm kiếm liên quan",
    "tim kiem lien quan",
    "giao đến",
    "giao den",
    "hỗ trợ khách hàng",
    "ho tro khach hang",
    "chính sách",
    "chinh sach",
    "về tiki",
    "ve tiki",
    "tải ứng dụng",
    "tai ung dung",
)

_TOPIC_STOPWORDS = {
    "các", "cac", "cho", "dùng", "dung", "loại", "loai", "nước", "nuoc",
    "và", "va", "từ", "tu", "là", "la", "những", "nhung", "một", "mot",
    "việc", "viec", "bằng", "bang", "theo", "hiện", "hien", "nay",
}


_GENERIC_QUERY_TOKENS = _TOPIC_STOPWORDS | {
    "không", "khong", "có", "co", "gì", "gi", "được", "duoc", "của", "cua",
    "với", "voi", "khi", "nên", "nen",
}

# Leading list numbering copied from competitor headings: "10. ", "2.1. ",
# "1)", "Bước 2:", "3 Hướng dẫn" / "2So sánh" (number then a capital).
# A count such as "8 sai lầm" or "5 điều" (number then lowercase) is kept.
_STEP_NUMBERING = re.compile(r"^\s*(?:bước|buoc|phần|phan|mục|muc)\s+\d+\s*[.:)\-–]?\s*", re.IGNORECASE)
_DOTTED_NUMBERING = re.compile(r"^\s*\d+(?:\.\d+)*\s*[.)]\s*")
_BARE_NUMBER = re.compile(r"^\s*\d+\s*")
_LATIN_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")
_MAX_TOPIC_CHARS = 90


def _clean_topic(topic: str) -> str:
    """Strip list numbering a competitor page put in front of its heading."""
    text = str(topic or "")
    stripped = _STEP_NUMBERING.sub("", text, count=1)
    if stripped == text:
        stripped = _DOTTED_NUMBERING.sub("", text, count=1)
    if stripped == text:
        match = _BARE_NUMBER.match(text)
        rest = text[match.end():] if match else ""
        if match and rest[:1].isupper():
            stripped = rest
    return " ".join(stripped.split())


def _foreign_brand_tokens(topic: str, own_brand: str | None = None) -> list[str]:
    """Return capitalised Latin-only words that look like product/brand names.

    Vietnamese words carry diacritics or are lowercase in headings; a token
    such as ``Tide``, ``OMO`` or ``MaxKleen`` names another brand's product.
    The site's own brand (e.g. host label ``fuwa`` → ``Fuwa3e``) is allowed.
    """
    own = (own_brand or "").casefold()
    hits = []
    for index, token in enumerate(re.findall(r"[\wÀ-ỹ]+", _clean_topic(topic))):
        if not _LATIN_NAME.match(token) or not any(char.isupper() for char in token):
            continue
        if index == 0 and token[1:].islower():
            continue  # Sentence-initial capital, e.g. "Top", "Review".
        if own and token.casefold().startswith(own):
            continue
        hits.append(token)
    return hits


def _own_brand_from_url(url: str) -> str:
    """First host label of the site being optimized, e.g. ``fuwa`` for fuwa.com.vn."""
    host = (urlparse(str(url or "")).hostname or "").removeprefix("www.")
    return host.split(".", 1)[0] if host else ""


def _bigrams(tokens: list[str]) -> set[tuple[str, str]]:
    return {(tokens[index], tokens[index + 1]) for index in range(len(tokens) - 1)}


def _topic_is_relevant(topic: str, keywords: list[str], *, own_brand: str | None = None) -> bool:
    """Keep content topics, not navigation/product-recommendation chrome.

    A topic must share a two-word phrase with a Sheet1 query, or be a
    how-to/comparison heading that still shares a non-generic query word.
    Single generic words ("rửa", "không", "hại") are not enough: that let
    "Bình nước cá nhân … không rửa … gây hại" through on a dish-soap query.
    """
    normalized = _norm(_clean_topic(topic))
    if not normalized or len(normalized) < 4 or len(normalized) > _MAX_TOPIC_CHARS:
        return False  # Too long: a paragraph/lead sentence, not a heading.
    if any(pattern in normalized for pattern in _TOPIC_NOISE_PATTERNS):
        return False
    if re.search(r"\b\d+\s*(?:ml|g|kg|l|lít|lit|món|mon)\b", normalized):
        return False
    if _foreign_brand_tokens(topic, own_brand):
        return False
    topic_tokens = re.findall(r"[\wÀ-ỹ]+", normalized)
    topic_bigrams = _bigrams(topic_tokens)
    content_overlap = False
    for keyword in keywords:
        query_tokens = re.findall(r"[\wÀ-ỹ]+", _norm(keyword))
        if topic_bigrams & _bigrams(query_tokens):
            return True
        if len(query_tokens) == 1 and query_tokens[0] in topic_tokens:
            return True
        if {token for token in query_tokens if len(token) >= 2 and token not in _GENERIC_QUERY_TOKENS} & set(topic_tokens):
            content_overlap = True
    has_marker = any(marker in normalized for marker in ("cách", "cach", "hướng dẫn", "huong dan", "so sánh", "so sanh"))
    return has_marker and content_overlap


def _topic_priority_score(topic: str) -> int:
    normalized = _norm(topic)
    if any(marker in normalized for marker in ("tiki", "bán chạy", "ban chay", "top ", "phổ biến trên thị trường", "pho bien tren thi truong")):
        return 0
    score = 1
    for marker in ("máy rửa chén", "may rua chen", "chuyên dụng", "chuyen dung", "hướng dẫn", "huong dan", "so sánh", "so sanh"):
        if marker in normalized:
            score += 3
    for marker in ("rửa bằng tay", "rua bang tay", "dùng cho", "dung cho", "lựa chọn", "lua chon"):
        if marker in normalized:
            score += 2
    return score


def _intent_for_keyword(keyword: str, serp: SerpSnapshot, evidence_ids: list[str]) -> IntentResult:
    normalized = _norm(keyword)
    if any(token in normalized for token in ("mua ", "giá", "gia ", "đặt", "dat ", "sản phẩm", "san pham")):
        dominant = "TRANSACTIONAL"
        task = "Tìm lựa chọn hoặc thực hiện giao dịch"
    elif any(token in normalized for token in ("so sánh", "so sanh", "nên chọn", "nen chon", "tốt nhất", "tot nhat")):
        dominant = "COMMERCIAL_INVESTIGATION"
        task = "So sánh lựa chọn trước quyết định"
    elif any(token in normalized for token in ("là gì", "la gi", "như thế nào", "nhu the nao", "có tác dụng", "co tac dung", "cách", "cach", "hướng dẫn", "huong dan")):
        dominant = "INFORMATIONAL"
        task = "Hiểu khái niệm hoặc hoàn thành một việc cụ thể"
    elif any(token in normalized for token in ("fuwa", "nếp sống xanh", "nep song xanh")):
        dominant = "NAVIGATIONAL"
        task = "Tìm một thương hiệu hoặc nguồn cụ thể"
    else:
        dominant = "INFORMATIONAL"
        task = "Tìm thông tin để giải quyết nhu cầu chưa rõ"
    page_types = ["article" if serp.organic_results else "unknown"]
    confidence = 0.82 if len(serp.organic_results) >= 3 else 0.55
    in_scope = dominant != "TRANSACTIONAL"
    rationale = "Phân loại dựa trên tín hiệu truy vấn và dạng kết quả organic; cần review nếu mixed intent."
    return IntentResult(keyword, dominant, [], confidence, page_types, task, in_scope, evidence_ids, rationale)


def _evidence_id(prefix: str, *parts: str) -> str:
    return f"ev_{prefix}_{sha256_text('|'.join(parts))[:12]}"


class ResearchEngine:
    def __init__(
        self,
        *,
        settings: Settings,
        content_fetcher: ContentFetcher,
        serp_provider: SerpProvider,
        aio_provider: AiOverviewProvider | None,
        budget: BudgetLedger,
    ) -> None:
        self.settings = settings
        self.content_fetcher = content_fetcher
        self.serp_provider = serp_provider
        self.aio_provider = aio_provider
        self.budget = budget

    def run(self, job_id: str, article: ArticleInput) -> ResearchReport:
        original = self.content_fetcher.fetch(article.url)
        keywords = [article.primary_keyword, *article.secondary_keywords]
        if len(keywords) > self.settings.serp.max_keywords_per_job:
            raise BudgetExceeded("Số keyword vượt max_keywords_per_job")
        serp_snapshots: list[SerpSnapshot] = []
        aio_snapshots: list[AiOverviewSnapshot] = []
        evidence: list[Evidence] = []
        competitor_rank_map: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
        warnings: list[str] = []

        for keyword in keywords:
            self.budget.reserve(estimated_cost_usd=0.0, requests=1)
            try:
                serp = self.serp_provider.search(
                    keyword,
                    locale=article.locale,
                    country=self.settings.country,
                    device=article.device,
                    own_url=article.url,
                )
            except ProviderError as exc:
                warnings.append(str(exc))
                continue
            serp_snapshots.append(serp)
            for result in serp.organic_results:
                ev_id = _evidence_id("serp", job_id, keyword, str(result.position), result.url)
                evidence.append(
                    Evidence(
                        ev_id,
                        result.url,
                        serp.snapshot_id,
                        "SERP_ORGANIC",
                        f"organic:{result.position}",
                        result.snippet,
                        0.55 if serp.provenance == Provenance.FIXTURE else 0.7,
                        serp.provenance,
                        note=(
                            "Fixture rank; not a Google observation"
                            if serp.provenance == Provenance.FIXTURE
                            else "Live SERP observation; verify source page before using factual claims"
                        ),
                    )
                )
                competitor_rank_map[result.url][keyword].append(result.position)
            if self.aio_provider is None or not self.settings.serp.include_ai_overview:
                aio_snapshots.append(
                    AiOverviewSnapshot(
                        snapshot_id="aio_not_requested_" + sha256_text(keyword)[:12],
                        query=keyword,
                        locale=article.locale,
                        country=self.settings.country,
                        device=article.device,
                        provider="none",
                        captured_at=utc_now(),
                        provenance=Provenance.MANUAL,
                        status=ObservationStatus.NOT_REQUESTED,
                    )
                )
            else:
                try:
                    aio = self.aio_provider.retrieve(serp, own_url=article.url)
                except ProviderError as exc:
                    aio = AiOverviewSnapshot(
                        snapshot_id="aio_error_" + sha256_text(keyword)[:12],
                        query=keyword,
                        locale=article.locale,
                        country=self.settings.country,
                        device=article.device,
                        provider="live-boundary",
                        captured_at=utc_now(),
                        provenance=Provenance.FIXTURE if self.settings.provenance_mode == Provenance.FIXTURE else Provenance.LIVE,
                        status=ObservationStatus.FETCH_FAILED,
                        error=str(exc),
                    )
                aio_snapshots.append(aio)
                for citation in aio.citations:
                    ev_id = _evidence_id("aio", job_id, keyword, citation.url)
                    evidence.append(Evidence(ev_id, citation.url, aio.snapshot_id, "AIO_CITATION", citation.locator, citation.title, 0.4, aio.provenance, note="AIO signal requires independent verification"))

        competitors: list[CompetitorObservation] = []
        for url, ranks in competitor_rank_map.items():
            if url.rstrip("/") == article.url.rstrip("/"):
                continue
            try:
                page = self.content_fetcher.fetch(url)
            except ProviderError as exc:
                page = PageSnapshot("page_error_" + sha256_text(url)[:12], url, url, utc_now(), None, Provenance.FIXTURE, ObservationStatus.UNKNOWN, None, None, error=str(exc))
            competitor_evidence = [item.evidence_id for item in evidence if item.source_url == url]
            if page.extraction_status != ObservationStatus.AVAILABLE:
                competitors.append(CompetitorObservation(url, page.snapshot_id, ObservationStatus.UNKNOWN, page.provenance, dict(ranks), evidence_ids=competitor_evidence, weakness_notes=["Không truy xuất được nội dung; coverage là UNKNOWN, không coi là thiếu."], error=page.error))
                continue
            headings = page.headings
            topic_names = [heading for heading in headings if not _norm(heading).startswith("fixture competitor")]
            competitors.append(CompetitorObservation(url, page.snapshot_id, ObservationStatus.AVAILABLE, page.provenance, dict(ranks), headings=headings, topics=topic_names, entities=topic_names, questions=[heading for heading in headings if "câu hỏi" in _norm(heading)], evidence_ids=competitor_evidence, weakness_notes=["Chỉ lưu phân tích section/excerpt tối thiểu; không sao chép prose."]))

        intent: list[IntentResult] = []
        for serp in serp_snapshots:
            ids = [item.evidence_id for item in evidence if item.snapshot_id == serp.snapshot_id]
            intent.append(_intent_for_keyword(serp.query, serp, ids))

        gap_cells, gaps = self._build_gaps(article, original, serp_snapshots, aio_snapshots, competitors, evidence, intent)
        if self.settings.provenance_mode == Provenance.FIXTURE:
            limitations = [
                "Dữ liệu nghiên cứu là FIXTURE synthetic; không phải Google SERP, AIO hoặc website thật.",
                "Provider live chưa được cấu hình/kiểm thử; không có fallback im lặng.",
                "GSC baseline: NOT_REQUESTED; không có số liệu traffic/ranking thật.",
                "Không sinh candidate, không audit publish và không ghi CMS trong Phase 1.",
            ]
        else:
            limitations = [
                "SERP/content snapshot lấy từ provider LIVE; mỗi claim mới vẫn cần kiểm chứng nguồn gốc.",
                "AI Overview chỉ là tín hiệu nghiên cứu và có thể FETCH_FAILED/NOT_AVAILABLE.",
                "GSC query/page mapping phải được xác minh riêng trước khi dùng query cluster.",
                "CMS write không nằm trong research/candidate batch; cần approval riêng qua publishing gate.",
            ]
        if original.extraction_status != ObservationStatus.AVAILABLE:
            warnings.append("Original snapshot không extract được; GAP confidence bị hạn chế")
        return ResearchReport(
            job_id=job_id,
            generated_at=utc_now(),
            mode="FIXTURE_DRY_RUN" if self.settings.provenance_mode == Provenance.FIXTURE else self.settings.mode,
            provenance=self.settings.provenance_mode,
            input=article,
            original=original,
            serp=serp_snapshots,
            ai_overview=aio_snapshots,
            competitors=competitors,
            evidence=evidence,
            intent=intent,
            gap_cells=gap_cells,
            gaps=gaps,
            limitations=limitations,
            budget=self.budget.as_dict(),
            warnings=warnings,
        )

    def _build_gaps(
        self,
        article: ArticleInput,
        original: PageSnapshot,
        serp: list[SerpSnapshot],
        aio: list[AiOverviewSnapshot],
        competitors: list[CompetitorObservation],
        evidence: list[Evidence],
        intents: list[IntentResult],
    ) -> tuple[list[GapCell], list[Gap]]:
        topic_to_evidence: dict[str, list[str]] = defaultdict(list)
        topics: dict[str, str] = {}
        keywords = [article.primary_keyword, *article.secondary_keywords]
        live = self.settings.provenance_mode == Provenance.LIVE
        own_brand = _own_brand_from_url(article.url)

        def _topic_key(topic: str) -> tuple[str, str] | None:
            display = _clean_topic(topic) if live else topic
            if live and not _topic_is_relevant(display, keywords, own_brand=own_brand):
                return None
            return _norm(display), display

        for competitor in competitors:
            for topic in competitor.topics:
                resolved = _topic_key(topic)
                if resolved is None:
                    continue
                key, display = resolved
                topics[key] = display
                topic_to_evidence[key].extend(competitor.evidence_ids)
        for overview in aio:
            for topic in overview.topics:
                resolved = _topic_key(topic)
                if resolved is None:
                    continue
                key, display = resolved
                topics.setdefault(key, display)
                topic_to_evidence[key].extend(item.evidence_id for item in evidence if item.snapshot_id == overview.snapshot_id)

        if self.settings.provenance_mode == Provenance.LIVE and len(topics) > 6:
            ranked_topics = sorted(topics.items(), key=lambda item: (-_topic_priority_score(item[1]), item[0]))
            topics = dict(ranked_topics[:6])

        original_text = _text(original)
        gaps: list[Gap] = []
        cells: list[GapCell] = []
        dominant = intents[0].dominant_intent if intents else "INFORMATIONAL"
        for key, display in sorted(topics.items()):
            supporting = [item for item in competitors if item.fetch_status == ObservationStatus.AVAILABLE and key in {_norm(_clean_topic(topic) if live else topic) for topic in item.topics}]
            unknown_support = any(item.fetch_status == ObservationStatus.UNKNOWN for item in competitors)
            if not supporting and unknown_support:
                original_status = CoverageStatus.UNKNOWN
                competitor_status = CoverageStatus.UNKNOWN
            elif not supporting:
                original_status = CoverageStatus.UNKNOWN
                competitor_status = CoverageStatus.UNKNOWN
            else:
                original_status = CoverageStatus.ADEQUATE if key in original_text else CoverageStatus.ABSENT
                competitor_status = CoverageStatus.ADEQUATE
            aio_status = CoverageStatus.ADEQUATE if any(key in {_norm(_clean_topic(topic) if live else topic) for topic in item.topics} for item in aio) else CoverageStatus.UNKNOWN
            evidence_ids = list(dict.fromkeys(topic_to_evidence.get(key, [])))
            cells.append(GapCell("topic", display, original_status, competitor_status, aio_status, evidence_ids, "UNKNOWN không đồng nghĩa ABSENT" if original_status == CoverageStatus.UNKNOWN else None))
            if original_status in {CoverageStatus.ABSENT, CoverageStatus.PARTIAL}:
                gap_type = "TOPIC_GAP" if "cơ chế" not in key else "DEPTH_GAP"
                score = 0.9 if dominant == "INFORMATIONAL" else 0.55
                provenance_label = "live" if self.settings.provenance_mode == Provenance.LIVE else "fixture"
                gaps.append(Gap(f"gap_{_slug(display)}", gap_type, display, original_status, "HIGH" if score >= 0.8 else "MEDIUM", score, evidence_ids, f"Topic có evidence {provenance_label} nhưng chưa thấy trong original snapshot.", "REVIEW_AND_ADD_WITH_VERIFIED_SOURCE", False))
            elif original_status == CoverageStatus.UNKNOWN:
                gaps.append(Gap(f"gap_{_slug(display)}", "UNKNOWN_COVERAGE", display, original_status, "REVIEW", 0.2, evidence_ids, "Không đủ dữ liệu để kết luận coverage.", "VERIFY_SOURCE_BEFORE_ACTION", True))
        return cells, sorted(gaps, key=lambda item: (-item.priority_score, item.topic))

