"""Provider contracts plus deterministic fixture adapters.

Live integrations intentionally fail closed until credentials, official API
contracts and budgets have been verified outside this repository.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from abc import ABC, abstractmethod
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .models import (
    AiCitation,
    AiOverviewSnapshot,
    ObservationStatus,
    PageSection,
    PageSnapshot,
    Provenance,
    SerpResult,
    SerpSnapshot,
    utc_now,
)
from .security import sha256_text, validate_public_url


class ProviderError(RuntimeError):
    pass


class LiveProviderUnavailable(ProviderError):
    pass


class HtmlCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.meta_description: str | None = None
        self.headings: list[tuple[int, str]] = []
        self.links: list[str] = []
        self._tag_stack: list[str] = []
        self._current_heading_level: int | None = None
        self._current_heading: list[str] = []
        self._current_title: list[str] = []
        self._current_paragraph: list[str] = []
        self.paragraphs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = dict(attrs)
        self._tag_stack.append(tag)
        if tag == "meta" and attrs_dict.get("name", "").lower() == "description":
            self.meta_description = attrs_dict.get("content") or ""
        if tag == "a" and attrs_dict.get("href"):
            self.links.append(str(attrs_dict["href"]))
        if tag == "title":
            self._current_title = []
        if re.fullmatch(r"h[1-4]", tag):
            self._current_heading_level = int(tag[1])
            self._current_heading = []
        if tag in {"p", "li"}:
            self._current_paragraph = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self._current_title:
            self.title_parts = self._current_title
        if re.fullmatch(r"h[1-4]", tag) and self._current_heading_level is not None:
            heading = " ".join("".join(self._current_heading).split())
            if heading:
                self.headings.append((self._current_heading_level, heading))
            self._current_heading_level = None
            self._current_heading = []
        if tag in {"p", "li"} and self._current_paragraph:
            text = " ".join("".join(self._current_paragraph).split())
            if text:
                self.paragraphs.append(text)
            self._current_paragraph = []
        if self._tag_stack:
            self._tag_stack.pop()

    def handle_data(self, data: str) -> None:
        if self._current_title is not None and self._tag_stack and self._tag_stack[-1] == "title":
            self._current_title.append(data)
        if self._current_heading_level is not None:
            self._current_heading.append(data)
        if self._current_paragraph is not None and self._tag_stack and self._tag_stack[-1] in {"p", "li"}:
            self._current_paragraph.append(data)


def _extract_html_snapshot(
    url: str,
    html: str,
    *,
    provenance: Provenance,
    status_code: int = 200,
    title_override: str | None = None,
    meta_description_override: str | None = None,
) -> PageSnapshot:
    collector = HtmlCollector()
    collector.feed(html)
    sections = [PageSection(f"section-{index}", heading, level, "") for index, (level, heading) in enumerate(collector.headings, start=1)]
    for index, section in enumerate(sections):
        section.text = collector.paragraphs[index] if index < len(collector.paragraphs) else ""
    title = " ".join("".join(collector.title_parts).split()) or None
    return PageSnapshot(
        snapshot_id="page_" + sha256_text(url + html)[:12],
        requested_url=url,
        final_url=url,
        fetched_at=utc_now(),
        status_code=status_code,
        provenance=provenance,
        extraction_status=ObservationStatus.AVAILABLE,
        content_hash=sha256_text(html),
        raw_html=html,
        title=title_override or title,
        meta_description=meta_description_override if meta_description_override is not None else collector.meta_description,
        headings=[heading for _, heading in collector.headings],
        sections=sections,
        links=collector.links,
        protected_blocks=["cta", "media", "shortcode"] if any(token in html.lower() for token in ("cta", "img", "shortcode")) else [],
    )


def extract_fixture_snapshot(url: str, html: str, *, status_code: int = 200) -> PageSnapshot:
    return _extract_html_snapshot(url, html, provenance=Provenance.FIXTURE, status_code=status_code)


FIXTURE_PAGES: dict[str, str] = {
    "https://example.com/eco-enzyme-la-gi": """
    <html><head><title>Eco enzyme là gì?</title><meta name="description" content="Fixture page về khái niệm eco enzyme."></head>
    <body><article><h1>Eco enzyme là gì?</h1><p>Đây là nội dung fixture để kiểm thử pipeline, không phải dữ liệu website thật.</p>
    <h2>Khái niệm cơ bản</h2><p>Giải thích khái niệm và bối cảnh sử dụng.</p>
    <h2>Một số ứng dụng</h2><p>Mô tả ứng dụng ở mức khái quát và nêu giới hạn.</p>
    <div class="cta">CTA hiện có cần được bảo toàn.</div></article></body></html>
    """,
    "https://example.com/nuoc-rua-chen-huu-co": """
    <html><head><title>Nước rửa chén hữu cơ</title></head><body><article>
    <h1>Nước rửa chén hữu cơ</h1><p>Fixture content cho kiểm thử input thứ hai.</p>
    <h2>Tiêu chí lựa chọn</h2><p>Kiểm tra thành phần, hướng dẫn và thông tin an toàn.</p>
    </article></body></html>
    """,
    "https://example.com/loi-song-xanh": """
    <html><head><title>Lối sống xanh</title></head><body><article>
    <h1>Lối sống xanh</h1><p>Fixture content cho kiểm thử input thứ ba.</p>
    <h2>Bắt đầu từ việc nhỏ</h2><p>Chọn hành động phù hợp với bối cảnh cá nhân.</p>
    </article></body></html>
    """,
}


def _fixture_competitor_html(topic: str, index: int) -> str:
    if "eco enzyme" in topic.casefold():
        topics = [
            ("Cơ chế hoạt động", "Giải thích quá trình lên men và các yếu tố ảnh hưởng ở mức fixture."),
            ("Cách sử dụng", "Mô tả các bước sử dụng, cần kiểm chứng trước khi áp dụng thực tế."),
            ("Lưu ý an toàn", "Nêu giới hạn và khuyến cáo không suy diễn thành tư vấn sức khỏe."),
            ("Ví dụ ứng dụng", "Ví dụ minh họa để kiểm thử coverage, không phải case study thật."),
            ("Câu hỏi thường gặp", "Các câu hỏi thường gặp được gắn nhãn dữ liệu fixture."),
        ]
        heading, paragraph = topics[(index - 1) % len(topics)]
    elif "nước rửa chén" in topic.casefold():
        heading, paragraph = ("Thành phần cần xem", "Đọc nhãn và thông tin nhà sản xuất trong dữ liệu minh họa.") if index % 2 else ("Hướng dẫn sử dụng", "Bám theo nhãn sản phẩm và khuyến cáo thực tế.")
    else:
        heading, paragraph = ("Bước thực hành", "Chia nhỏ hành động và theo dõi khả năng duy trì.") if index % 2 else ("Tác động và giới hạn", "Không suy diễn tác động nếu thiếu dữ liệu đo lường.")
    return f"""<html><head><title>Fixture competitor {index}</title></head><body><article>
    <h1>{topic}</h1><p>Nội dung đối thủ giả lập số {index}; không dùng làm nguồn sự thật.</p>
    <h2>{heading}</h2><p>{paragraph}</p><h2>Gợi ý kiểm chứng</h2><p>Đây là excerpt fixture ngắn.</p>
    </article></body></html>"""


class ContentFetcher(ABC):
    @abstractmethod
    def fetch(self, url: str) -> PageSnapshot:
        raise NotImplementedError


class FixtureContentFetcher(ContentFetcher):
    def fetch(self, url: str) -> PageSnapshot:
        validate_public_url(url)
        if "timeout" in url or "forbidden" in url:
            return PageSnapshot(
                snapshot_id="page_error_" + sha256_text(url)[:12],
                requested_url=url,
                final_url=url,
                fetched_at=utc_now(),
                status_code=403 if "forbidden" in url else None,
                provenance=Provenance.FIXTURE,
                extraction_status=ObservationStatus.UNKNOWN,
                content_hash=None,
                raw_html=None,
                error="FIXTURE: simulated access failure; content unknown",
            )
        html = FIXTURE_PAGES.get(url)
        if html is None:
            host = urlsplit(url).hostname or "fixture"
            html = _fixture_competitor_html(urlsplit(url).path.strip("/") or host, 1)
        return extract_fixture_snapshot(url, html)


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req: Request, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None


def _read_provider_env(path: str | Path | None) -> dict[str, str]:
    """Read an explicit provider env file without printing secret values."""

    values = {key: value for key, value in os.environ.items()}
    if path is None:
        return values
    env_path = Path(path)
    if not env_path.is_file():
        raise LiveProviderUnavailable(f"Không tìm thấy provider env file: {env_path}")
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise LiveProviderUnavailable(f"Không đọc được provider env file: {env_path}") from exc
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value
    return values


class LiveContentFetcher(ContentFetcher):
    """Fetch the owned FUWA post from raw WordPress content and competitors via HTTPS."""

    def __init__(self, *, wp_env_file: str | Path | None = None, timeout_seconds: int = 20) -> None:
        self.wp_env_file = Path(wp_env_file) if wp_env_file else None
        self.timeout_seconds = timeout_seconds
        self._opener = build_opener(_NoRedirectHandler())

    def _fetch_public(self, url: str) -> PageSnapshot:
        try:
            validate_public_url(url)
        except ValueError as exc:
            raise LiveProviderUnavailable(f"Live content URL không hợp lệ: {exc}") from exc
        request = Request(
            url,
            method="GET",
            headers={"Accept": "text/html,application/xhtml+xml", "User-Agent": "SEO-Content-Optimization-Agent/0.1"},
        )
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                status_code = int(response.getcode()) if hasattr(response, "getcode") else 200
                final_url = str(response.geturl())
                raw = response.read(2_000_000)
        except HTTPError as exc:
            raise LiveProviderUnavailable(f"Live content GET lỗi HTTP {exc.code}: {url}") from exc
        except (URLError, TimeoutError, OSError, HTTPException) as exc:
            raise LiveProviderUnavailable(f"Live content GET thất bại: {url}") from exc
        if final_url.rstrip("/") != url.rstrip("/"):
            raise LiveProviderUnavailable(f"Live content GET redirect không được phép: {url}")
        if not 200 <= status_code < 300:
            raise LiveProviderUnavailable(f"Live content GET trả HTTP {status_code}: {url}")
        html = raw.decode("utf-8", errors="replace")
        return _extract_html_snapshot(url, html, provenance=Provenance.LIVE, status_code=status_code)

    def _fetch_owned_post(self, url: str) -> PageSnapshot:
        if self.wp_env_file is None:
            raise LiveProviderUnavailable("Live FUWA snapshot cần --wp-env-file để đọc content.raw từ WordPress")
        try:
            from .wordpress_post_writer import WordPressPostWriteTest

            reader = WordPressPostWriteTest(self.wp_env_file)
            post_id = reader.resolve_post_id(url)
            post = reader.get_post_for_edit(post_id)
            content = post.get("content") if isinstance(post.get("content"), dict) else {}
            raw_html = content.get("raw")
            if not isinstance(raw_html, str) or not raw_html.strip():
                raise LiveProviderUnavailable("WordPress Post không trả content.raw")
            title = post.get("title") if isinstance(post.get("title"), dict) else {}
            return _extract_html_snapshot(
                url,
                raw_html,
                provenance=Provenance.LIVE,
                title_override=title.get("raw") if isinstance(title.get("raw"), str) else None,
            )
        except LiveProviderUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize adapter errors
            raise LiveProviderUnavailable(f"Không đọc được raw WordPress Post qua GET: {url}") from exc

    def fetch(self, url: str) -> PageSnapshot:
        host = (urlsplit(url).hostname or "").casefold()
        if host == "fuwa.com.vn":
            return self._fetch_owned_post(url)
        return self._fetch_public(url)


class SerpProvider(ABC):
    @abstractmethod
    def search(self, query: str, *, locale: str, country: str, device: str, own_url: str | None = None) -> SerpSnapshot:
        raise NotImplementedError


def _fixture_serp_urls(query: str) -> list[str]:
    normalized = query.casefold()
    if "eco enzyme" in normalized:
        return [
            "https://fixture.example/eco-enzyme/co-che-hoat-dong",
            "https://fixture.example/eco-enzyme/ung-dung",
            "https://example.com/eco-enzyme-la-gi",
            "https://fixture.example/eco-enzyme/luu-y-an-toan",
            "https://fixture.example/eco-enzyme/cau-hoi",
        ]
    if "nước rửa chén" in normalized or "nuoc rua chen" in normalized:
        return [
            "https://fixture.example/homecare/tieu-chi",
            "https://example.com/nuoc-rua-chen-huu-co",
            "https://fixture.example/homecare/huong-dan",
            "https://fixture.example/homecare/thanh-phan",
            "https://fixture.example/homecare/faq",
        ]
    return [
        "https://fixture.example/green/bat-dau",
        "https://fixture.example/green/thoi-quen",
        "https://example.com/loi-song-xanh",
        "https://fixture.example/green/tac-dong",
        "https://fixture.example/green/faq",
    ]


class FixtureSerpProvider(SerpProvider):
    def search(self, query: str, *, locale: str, country: str, device: str, own_url: str | None = None) -> SerpSnapshot:
        urls = _fixture_serp_urls(query)
        results = [
            SerpResult(
                position=index,
                url=url,
                title=f"FIXTURE result {index}: {query}",
                snippet=f"Snippet fixture cho truy vấn '{query}', không phải kết quả Google thật.",
                is_own_url=bool(own_url and url.rstrip("/") == own_url.rstrip("/")),
            )
            for index, url in enumerate(urls[:5], start=1)
        ]
        return SerpSnapshot(
            snapshot_id="serp_" + sha256_text("|".join([query, locale, country, device]))[:12],
            query=query,
            locale=locale,
            country=country,
            device=device,
            provider="fixture",
            captured_at=utc_now(),
            provenance=Provenance.FIXTURE,
            organic_results=results,
            excluded_features=["ads", "ai_overview", "paa", "local_pack"],
            warnings=["FIXTURE: organic positions are synthetic and must not be treated as Google rankings"],
        )


class LiveSerpProvider(SerpProvider):
    """Configured DataForSEO/SerpApi adapter; no network call without explicit paid budget."""

    def __init__(
        self,
        provider_name: str = "live",
        *,
        credentials_file: str | Path | None = None,
        allow_paid_calls: bool = False,
        max_results: int = 5,
        timeout_seconds: int = 30,
    ) -> None:
        self.provider_name = str(provider_name or "").strip().casefold()
        self.credentials = _read_provider_env(credentials_file)
        self.allow_paid_calls = allow_paid_calls
        self.max_results = max(1, int(max_results))
        self.timeout_seconds = timeout_seconds
        self._opener = build_opener(_NoRedirectHandler())
        if self.provider_name in {"fixture", "", "live"}:
            raise LiveProviderUnavailable("Live SERP cần provider dataforseo hoặc serpapi; không fallback fixture")
        if not self.allow_paid_calls:
            raise LiveProviderUnavailable("Live SERP có thể phát sinh phí; bật budget.allow_paid_calls và giới hạn ngân sách trước khi chạy")
        if self.provider_name in {"dataforseo", "data_for_seo"}:
            if not self.credentials.get("DATAFORSEO_LOGIN") or not self.credentials.get("DATAFORSEO_PASSWORD"):
                raise LiveProviderUnavailable("Thiếu DATAFORSEO_LOGIN/DATAFORSEO_PASSWORD trong provider env")
        elif self.provider_name in {"serpapi", "serp_api"}:
            if not self.credentials.get("SERPAPI_KEY"):
                raise LiveProviderUnavailable("Thiếu SERPAPI_KEY trong provider env")
        else:
            raise LiveProviderUnavailable(f"Live SERP provider không được hỗ trợ: {provider_name}")

    @staticmethod
    def _location_params(*, country: str, credentials: dict[str, str]) -> dict[str, str]:
        return {
            "location_name": credentials.get("SERP_LOCATION_NAME") or ("Vietnam" if country.upper() == "VN" else country),
            "language_code": credentials.get("SERP_LANGUAGE_CODE") or ("vi" if country.upper() == "VN" else "en"),
        }

    def _request_json(self, method: str, url: str, *, payload: dict[str, Any] | None = None, query: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> Any:
        request_url = url
        if query:
            request_url = f"{url}?{urlencode(query)}"
        body = None
        request_headers = {"Accept": "application/json", "User-Agent": "SEO-Content-Optimization-Agent/0.1"}
        request_headers.update(headers or {})
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        request = Request(request_url, method=method, data=body, headers=request_headers)
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                raw = response.read(5_000_000)
        except HTTPError as exc:
            raise LiveProviderUnavailable(f"SERP provider HTTP {exc.code}") from exc
        except (URLError, TimeoutError, OSError, HTTPException) as exc:
            raise LiveProviderUnavailable("SERP provider không kết nối được") from exc
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LiveProviderUnavailable("SERP provider trả JSON không hợp lệ") from exc

    def _search_dataforseo(self, query: str, *, country: str, device: str) -> tuple[list[SerpResult], str, list[str]]:
        import base64

        token = base64.b64encode(f"{self.credentials['DATAFORSEO_LOGIN']}:{self.credentials['DATAFORSEO_PASSWORD']}".encode("utf-8")).decode("ascii")
        payload = {
            "language_code": self._location_params(country=country, credentials=self.credentials)["language_code"],
            "location_name": self._location_params(country=country, credentials=self.credentials)["location_name"],
            "keyword": query,
            "se_domain": self.credentials.get("SERP_SE_DOMAIN") or "google.com.vn",
            "device": "mobile" if device.casefold() == "mobile" else "desktop",
            "depth": self.max_results,
        }
        response = self._request_json(
            "POST",
            "https://api.dataforseo.com/v3/serp/google/organic/live/advanced",
            payload=[payload],
            headers={"Authorization": f"Basic {token}"},
        )
        tasks = response.get("tasks") if isinstance(response, dict) else None
        task = tasks[0] if isinstance(tasks, list) and tasks else {}
        if task.get("status_code") not in {None, 20000}:
            raise LiveProviderUnavailable(f"DataForSEO trả lỗi task {task.get('status_code')}")
        result_sets = task.get("result") if isinstance(task, dict) else None
        result = result_sets[0] if isinstance(result_sets, list) and result_sets else {}
        items = result.get("items") if isinstance(result, dict) else None
        organic: list[SerpResult] = []
        for item in items or []:
            if not isinstance(item, dict) or item.get("type") not in {"organic", "organic_special"}:
                continue
            link = str(item.get("url") or "").strip()
            title = str(item.get("title") or "").strip()
            if not link or not title:
                continue
            position = int(item.get("rank_absolute") or item.get("rank_group") or len(organic) + 1)
            organic.append(SerpResult(position, link, title, str(item.get("description") or ""), is_own_url=False))
            if len(organic) >= self.max_results:
                break
        return organic, "dataforseo", []

    def _search_serpapi(self, query: str, *, locale: str, country: str, device: str) -> tuple[list[SerpResult], str, list[str]]:
        response = self._request_json(
            "GET",
            "https://serpapi.com/search.json",
            query={
                "engine": "google",
                "q": query,
                "api_key": self.credentials["SERPAPI_KEY"],
                "hl": "vi" if country.upper() == "VN" else locale.split("-")[0],
                "gl": country.lower(),
                "device": "mobile" if device.casefold() == "mobile" else "desktop",
                "num": self.max_results,
            },
        )
        if response.get("error") if isinstance(response, dict) else False:
            raise LiveProviderUnavailable("SerpApi trả lỗi khi truy vấn SERP")
        organic: list[SerpResult] = []
        for item in (response.get("organic_results", []) if isinstance(response, dict) else []):
            if not isinstance(item, dict):
                continue
            link = str(item.get("link") or "").strip()
            title = str(item.get("title") or "").strip()
            if not link or not title:
                continue
            organic.append(SerpResult(int(item.get("position") or len(organic) + 1), link, title, str(item.get("snippet") or ""), is_own_url=False))
            if len(organic) >= self.max_results:
                break
        return organic, "serpapi", []

    def search(self, query: str, *, locale: str, country: str, device: str, own_url: str | None = None) -> SerpSnapshot:
        if self.provider_name in {"dataforseo", "data_for_seo"}:
            organic, provider, warnings = self._search_dataforseo(query, country=country, device=device)
        else:
            organic, provider, warnings = self._search_serpapi(query, locale=locale, country=country, device=device)
        for item in organic:
            item.is_own_url = bool(own_url and item.url.rstrip("/") == own_url.rstrip("/"))
        return SerpSnapshot(
            snapshot_id="serp_" + hashlib.sha256(f"{provider}|{query}|{locale}|{country}|{device}".encode("utf-8")).hexdigest()[:12],
            query=query,
            locale=locale,
            country=country,
            device=device,
            provider=provider,
            captured_at=utc_now(),
            provenance=Provenance.LIVE,
            organic_results=organic,
            excluded_features=["ai_overview"],
            warnings=warnings,
        )


class CodexWebResearchBundle:
    """Validated research captured by a web-enabled Codex automation.

    The bundle is deliberately read-only input to the local pipeline. It must
    be scoped to a canonical workbook hash and target URL; missing or malformed
    data fails closed instead of being replaced by fixture output.
    """

    def __init__(self, path: str | Path, *, expected_source_sha256: str | None = None) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise LiveProviderUnavailable(f"Không tìm thấy web research artifact: {self.path}")
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise LiveProviderUnavailable(f"Web research artifact không đọc được: {self.path}") from exc
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            raise LiveProviderUnavailable("Web research artifact sai schema_version")
        if str(payload.get("provenance") or "") != Provenance.CODEX_WEB.value:
            raise LiveProviderUnavailable("Web research artifact phải có provenance=CODEX_WEB")
        source_sha256 = str(payload.get("source_workbook_sha256") or "")
        if expected_source_sha256 and source_sha256 != expected_source_sha256:
            raise LiveProviderUnavailable("Web research artifact không khớp hash workbook Sheet1")
        targets = payload.get("targets")
        if not isinstance(targets, dict) or not targets:
            raise LiveProviderUnavailable("Web research artifact thiếu targets")
        self.payload = payload
        self.source_workbook_sha256 = source_sha256
        self.targets: dict[str, dict[str, Any]] = {}
        for raw_url, target in targets.items():
            url = validate_public_url(str(raw_url))
            if not isinstance(target, dict) or not isinstance(target.get("queries"), dict):
                raise LiveProviderUnavailable(f"Web research target thiếu queries: {url}")
            self.targets[url.rstrip("/")] = target

    def record(self, *, query: str, own_url: str | None) -> dict[str, Any]:
        if not own_url:
            raise LiveProviderUnavailable("Web research cần own_url để kiểm tra phạm vi")
        normalized_url = validate_public_url(own_url).rstrip("/")
        target = self.targets.get(normalized_url)
        if target is None:
            raise LiveProviderUnavailable(f"Web research không có target URL: {own_url}")
        queries = target.get("queries")
        record = queries.get(query) if isinstance(queries, dict) else None
        if not isinstance(record, dict):
            raise LiveProviderUnavailable(f"Web research không có đúng query Sheet1: {query}")
        return record


class CodexWebSerpProvider(SerpProvider):
    """Replay a validated web-research artifact as live research evidence."""

    def __init__(self, artifact_path: str | Path, *, max_results: int = 5) -> None:
        self.bundle = CodexWebResearchBundle(artifact_path)
        self.max_results = max(1, int(max_results))

    def search(self, query: str, *, locale: str, country: str, device: str, own_url: str | None = None) -> SerpSnapshot:
        record = self.bundle.record(query=query, own_url=own_url)
        organic = record.get("organic_results")
        if not isinstance(organic, list):
            raise LiveProviderUnavailable(f"Web research thiếu organic_results: {query}")
        results: list[SerpResult] = []
        for index, item in enumerate(organic[: self.max_results], start=1):
            if not isinstance(item, dict):
                raise LiveProviderUnavailable(f"Web research organic result không hợp lệ: {query}")
            url = validate_public_url(str(item.get("url") or ""))
            title = str(item.get("title") or "").strip()
            if not title:
                raise LiveProviderUnavailable(f"Web research organic result thiếu title: {query}")
            try:
                position = int(item.get("position") or index)
            except (TypeError, ValueError) as exc:
                raise LiveProviderUnavailable(f"Web research organic result sai position: {query}") from exc
            results.append(SerpResult(
                position=position,
                url=url,
                title=title,
                snippet=str(item.get("snippet") or "").strip(),
                result_type=str(item.get("result_type") or "organic"),
                is_own_url=bool(own_url and url.rstrip("/") == own_url.rstrip("/")),
            ))
        if not results:
            raise LiveProviderUnavailable(f"Web research không có organic result: {query}")
        captured_at = str(record.get("captured_at") or self.bundle.payload.get("captured_at") or utc_now())
        return SerpSnapshot(
            snapshot_id="serp_" + hashlib.sha256(f"codex_web|{query}|{captured_at}".encode("utf-8")).hexdigest()[:12],
            query=query,
            locale=locale,
            country=country,
            device=device,
            provider="codex_web",
            captured_at=captured_at,
            provenance=Provenance.CODEX_WEB,
            organic_results=results,
            excluded_features=["ads"],
            warnings=[str(item) for item in record.get("warnings", []) if str(item).strip()],
        )


class AiOverviewProvider(ABC):
    @abstractmethod
    def retrieve(self, serp: SerpSnapshot, *, own_url: str | None = None) -> AiOverviewSnapshot:
        raise NotImplementedError


class FixtureAiOverviewProvider(AiOverviewProvider):
    def retrieve(self, serp: SerpSnapshot, *, own_url: str | None = None) -> AiOverviewSnapshot:
        query = serp.query.casefold()
        if "lối sống xanh" in query or "loi song xanh" in query:
            status = ObservationStatus.PARTIAL
            answer_blocks = ["FIXTURE partial answer: bắt đầu từ hành động nhỏ và kiểm chứng nguồn."]
            citations = [AiCitation("https://fixture.example/green/source", "FIXTURE source")]
            topics = ["bắt đầu từ việc nhỏ", "giới hạn"]
        elif "eco enzyme có tác dụng" in query or "nuoc rua chen" in query:
            status = ObservationStatus.NOT_AVAILABLE
            answer_blocks = []
            citations = []
            topics = []
        elif "cách làm" in query:
            status = ObservationStatus.FETCH_FAILED
            answer_blocks = []
            citations = []
            topics = []
        else:
            status = ObservationStatus.AVAILABLE
            answer_blocks = ["FIXTURE answer block: nêu khái niệm, cơ chế và giới hạn cần kiểm chứng."]
            citations = [AiCitation("https://fixture.example/source/primary", "FIXTURE primary citation", "summary")]
            topics = ["khái niệm", "cơ chế hoạt động", "lưu ý an toàn"]
        own_cited = None if status in {ObservationStatus.NOT_AVAILABLE, ObservationStatus.FETCH_FAILED} else bool(own_url and any(own_url == item.url for item in citations))
        return AiOverviewSnapshot(
            snapshot_id="aio_" + sha256_text(serp.snapshot_id)[:12],
            query=serp.query,
            locale=serp.locale,
            country=serp.country,
            device=serp.device,
            provider="fixture",
            captured_at=utc_now(),
            provenance=Provenance.FIXTURE,
            status=status,
            answer_blocks=answer_blocks,
            citations=citations,
            topics=topics,
            own_url_cited=own_cited,
            error="FIXTURE: simulated provider error" if status == ObservationStatus.FETCH_FAILED else None,
        )


class LiveAiOverviewProvider(AiOverviewProvider):
    def retrieve(self, serp: SerpSnapshot, *, own_url: str | None = None) -> AiOverviewSnapshot:
        raise LiveProviderUnavailable("Live AIO provider chưa được cấu hình/kiểm thử; không tạo AIO bằng LLM")


class CodexWebAiOverviewProvider(AiOverviewProvider):
    """Read AIO observations captured by the same web-research bundle."""

    def __init__(self, artifact_path: str | Path) -> None:
        self.bundle = CodexWebResearchBundle(artifact_path)

    def retrieve(self, serp: SerpSnapshot, *, own_url: str | None = None) -> AiOverviewSnapshot:
        record = self.bundle.record(query=serp.query, own_url=own_url)
        raw = record.get("ai_overview")
        if not isinstance(raw, dict):
            return AiOverviewSnapshot(
                snapshot_id="aio_not_requested_" + sha256_text(serp.query)[:12],
                query=serp.query,
                locale=serp.locale,
                country=serp.country,
                device=serp.device,
                provider="codex_web",
                captured_at=serp.captured_at,
                provenance=Provenance.CODEX_WEB,
                status=ObservationStatus.NOT_REQUESTED,
            )
        try:
            status = ObservationStatus(str(raw.get("status") or "NOT_REQUESTED").upper())
        except ValueError as exc:
            raise LiveProviderUnavailable(f"Web research AIO status không hợp lệ: {serp.query}") from exc
        citations: list[AiCitation] = []
        for item in raw.get("citations", []) if isinstance(raw.get("citations"), list) else []:
            if not isinstance(item, dict):
                continue
            citations.append(AiCitation(
                validate_public_url(str(item.get("url") or "")),
                str(item.get("title") or "").strip() or None,
                str(item.get("locator") or "").strip() or None,
            ))
        return AiOverviewSnapshot(
            snapshot_id="aio_" + sha256_text(serp.snapshot_id)[:12],
            query=serp.query,
            locale=serp.locale,
            country=serp.country,
            device=serp.device,
            provider="codex_web",
            captured_at=str(raw.get("captured_at") or serp.captured_at),
            provenance=Provenance.CODEX_WEB,
            status=status,
            answer_blocks=[str(item) for item in raw.get("answer_blocks", []) if str(item).strip()],
            citations=citations,
            topics=[str(item) for item in raw.get("topics", []) if str(item).strip()],
            own_url_cited=raw.get("own_url_cited") if isinstance(raw.get("own_url_cited"), bool) else None,
            error=str(raw.get("error") or "").strip() or None,
        )


class SearchConsoleProvider(ABC):
    @abstractmethod
    def baseline(self, url: str) -> dict[str, Any]:
        raise NotImplementedError


class NotRequestedSearchConsoleProvider(SearchConsoleProvider):
    def baseline(self, url: str) -> dict[str, Any]:
        return {"status": ObservationStatus.NOT_REQUESTED.value, "url": url, "provenance": Provenance.MANUAL.value, "note": "GSC chưa được cấu hình; thiếu dữ liệu không phải zero"}


class LLMProvider(ABC):
    @abstractmethod
    def generate_structured(self, task: str, context: dict[str, Any], output_schema: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class DisabledLlmProvider(LLMProvider):
    def generate_structured(self, task: str, context: dict[str, Any], output_schema: dict[str, Any]) -> dict[str, Any]:
        raise LiveProviderUnavailable("LLM runtime chưa được cấu hình; Phase 1 không cần LLM")


class CmsProvider(ABC):
    @abstractmethod
    def resolve(self, url: str) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def update(self, identity: dict[str, Any], patch: dict[str, Any], expected_version: str) -> dict[str, Any]:
        raise NotImplementedError


class DryRunCmsProvider(CmsProvider):
    def __init__(self) -> None:
        self.write_requests = 0

    def resolve(self, url: str) -> dict[str, Any]:
        return {"status": "NOT_REQUESTED", "url": url, "reason": "Phase 1 không resolve CMS"}

    def update(self, identity: dict[str, Any], patch: dict[str, Any], expected_version: str) -> dict[str, Any]:
        self.write_requests += 1
        raise PermissionError("CMS write bị khóa trong dry-run")

