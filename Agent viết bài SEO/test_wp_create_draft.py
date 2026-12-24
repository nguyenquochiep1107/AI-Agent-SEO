"""Create and verify one WordPress draft for the FUWA3E connection test.

The script is intentionally limited to:
1. GET the posts collection to check the requested slug.
2. GET the authenticated user when a new draft is needed.
3. POST one draft only when the slug does not exist.
4. GET the resulting post to verify its saved state and content.

Automatic redirects are disabled so HTTP Basic Authentication is never
forwarded to another host. Credentials, headers, and response bodies are
never printed.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv


REQUEST_TIMEOUT_SECONDS = 20
TITLE = "TEST AI SEO AGENT – FUWA3E (KHÔNG XUẤT BẢN)"
SLUG = "kiem-tra-ket-noi-ai-seo-fuwa-20261103"
CONTENT = """<p>Đây là bài viết kiểm thử khả năng tự động tạo nội dung và đăng bài nháp từ Codex lên WordPress.</p>
<h2>AI SEO Agent là gì?</h2>
<p>Giới thiệu ngắn gọn về hệ thống tự động hóa nội dung SEO.</p>
<h2>Quy trình hoạt động</h2>
<h3>Tạo nội dung bằng AI</h3>
<h3>Kết nối WordPress REST API</h3>
<h3>Lên lịch xuất bản tự động</h3>
<p>Bài viết này chỉ phục vụ kiểm tra kỹ thuật, không sử dụng để xuất bản công khai.</p>"""


def load_credentials() -> tuple[str, str, str]:
    """Load credentials only from the project .env file."""
    dotenv_path = Path(__file__).resolve().with_name(".env")
    if not dotenv_path.is_file():
        raise RuntimeError(".env file was not found in the project directory")

    load_dotenv(dotenv_path=dotenv_path, override=True)

    base_url = os.getenv("WP_BASE_URL", "").strip().rstrip("/")
    username = os.getenv("WP_USERNAME", "").strip()
    application_password = os.getenv("WP_APPLICATION_PASSWORD", "").strip()

    missing = [
        name
        for name, value in (
            ("WP_BASE_URL", base_url),
            ("WP_USERNAME", username),
            ("WP_APPLICATION_PASSWORD", application_password),
        )
        if not value
    ]
    if missing:
        raise RuntimeError("missing required .env variable(s): " + ", ".join(missing))

    parsed_url = urlparse(base_url)
    if parsed_url.scheme != "https" or not parsed_url.netloc:
        raise RuntimeError("WP_BASE_URL must be a valid HTTPS URL")

    return base_url, username, application_password


def safe_error_fields(
    response: requests.Response,
    base_url: str,
    username: str,
    application_password: str,
) -> tuple[str, str]:
    """Extract only sanitized WordPress code/message fields."""
    try:
        payload = response.json()
    except ValueError:
        return "unavailable", "WordPress returned a response that was not valid JSON"

    code = str(payload.get("code") or "unavailable")
    message = str(payload.get("message") or "unavailable")
    for secret_or_private_value in (base_url, username, application_password):
        if secret_or_private_value:
            message = message.replace(secret_or_private_value, "[redacted]")
    message = re.sub(r"<[^>]*>", "", message).strip()
    return code, message


def print_api_failure(
    response: requests.Response,
    base_url: str,
    username: str,
    application_password: str,
) -> None:
    """Print a safe, compact failure report without the response body."""
    print(f"HTTP status: {response.status_code}")
    code, message = safe_error_fields(
        response, base_url, username, application_password
    )
    print(f"WordPress code: {code}")
    print(f"WordPress message: {message}")


def request(
    session: requests.Session,
    method: str,
    url: str,
    auth: tuple[str, str],
    **kwargs: object,
) -> requests.Response:
    """Send one authenticated request without following redirects."""
    return session.request(
        method,
        url,
        auth=auth,
        allow_redirects=False,
        timeout=REQUEST_TIMEOUT_SECONDS,
        **kwargs,
    )


def edit_url(base_url: str, post_id: int) -> str:
    return f"{base_url}/wp-admin/post.php?post={post_id}&action=edit"


def print_post_verification(
    label: str,
    response: requests.Response,
    post: dict[str, object],
    base_url: str,
) -> bool:
    """Print safe post metadata and verify the draft payload."""
    post_id = post.get("id")
    title_data = post.get("title") or {}
    content_data = post.get("content") or {}
    title = title_data.get("raw") if isinstance(title_data, dict) else None
    slug = post.get("slug")
    status = post.get("status")
    comment_status = post.get("comment_status")
    author_id = post.get("author")
    saved_content = content_data.get("raw") if isinstance(content_data, dict) else None

    print(f"{label} HTTP status: {response.status_code}")
    print(f"Post ID: {post_id}")
    print(f"Title: {title or TITLE}")
    print(f"Slug: {slug}")
    print(f"Edit URL: {edit_url(base_url, int(post_id))}")
    print(f"Status: {status}")
    print(f"Author ID: {author_id}")
    print(f"Comment status: {comment_status}")
    print(f"Content HTML check: {'PASS' if saved_content == CONTENT else 'FAIL'}")

    return (
        status == "draft"
        and slug == SLUG
        and saved_content == CONTENT
        and comment_status == "closed"
    )


def main() -> int:
    try:
        base_url, username, application_password = load_credentials()
    except RuntimeError as exc:
        print(f"Configuration error: {exc}")
        return 1

    auth = (username, application_password)
    posts_endpoint = f"{base_url}/wp-json/wp/v2/posts"
    session = requests.Session()
    session.headers.update({"Accept": "application/json"})

    try:
        existing_response = request(
            session,
            "GET",
            posts_endpoint,
            auth,
            params={
                "slug": SLUG,
                "status": "any",
                "context": "edit",
                "per_page": 100,
            },
        )
    except requests.exceptions.RequestException:
        print("HTTP status: unavailable")
        print("Possible cause: the slug-check GET request could not be completed")
        return 1

    if not existing_response.ok:
        print_api_failure(existing_response, base_url, username, application_password)
        return 1
    if 300 <= existing_response.status_code < 400:
        print("Redirect detected; no credential was forwarded and no post was changed")
        return 1

    try:
        existing_posts = existing_response.json()
    except ValueError:
        print(f"HTTP status: {existing_response.status_code}")
        print("Possible cause: the slug-check response was not valid JSON")
        return 1

    if not isinstance(existing_posts, list):
        print(f"HTTP status: {existing_response.status_code}")
        print("Possible cause: the slug-check response had an unexpected JSON shape")
        return 1

    if existing_posts:
        existing_id = existing_posts[0].get("id")
        if not isinstance(existing_id, int):
            print("Existing slug found, but its post ID was unavailable")
            return 1

        try:
            existing_check = request(
                session,
                "GET",
                f"{posts_endpoint}/{existing_id}",
                auth,
                params={"context": "edit"},
            )
        except requests.exceptions.RequestException:
            print("HTTP status: unavailable")
            print("Possible cause: the existing-post GET request could not be completed")
            return 1

        if not existing_check.ok:
            print_api_failure(existing_check, base_url, username, application_password)
            return 1

        try:
            existing_post = existing_check.json()
        except ValueError:
            print(f"HTTP status: {existing_check.status_code}")
            print("Possible cause: the existing-post response was not valid JSON")
            return 1

        print("Result: matching slug already exists; no POST was sent")
        verified = print_post_verification(
            "Existing post check", existing_check, existing_post, base_url
        )
        print(f"Final draft verification: {'PASS' if verified else 'FAIL'}")
        return 0 if verified else 1

    try:
        user_response = request(
            session,
            "GET",
            f"{base_url}/wp-json/wp/v2/users/me",
            auth,
            params={"context": "edit"},
        )
    except requests.exceptions.RequestException:
        print("HTTP status: unavailable")
        print("Possible cause: the authenticated-user GET request could not be completed")
        return 1

    if not user_response.ok:
        print_api_failure(user_response, base_url, username, application_password)
        return 1

    try:
        user = user_response.json()
        author_id = user["id"]
    except (ValueError, KeyError, TypeError):
        print(f"HTTP status: {user_response.status_code}")
        print("Possible cause: the authenticated-user response did not contain a valid ID")
        return 1

    payload = {
        "title": TITLE,
        "slug": SLUG,
        "content": CONTENT,
        "status": "draft",
        "author": author_id,
        "comment_status": "closed",
    }

    try:
        create_response = request(
            session,
            "POST",
            posts_endpoint,
            auth,
            json=payload,
            headers={"Content-Type": "application/json"},
        )
    except requests.exceptions.RequestException:
        print("HTTP status: unavailable")
        print("Possible cause: the draft-creation POST request could not be completed")
        print("No retry was attempted")
        return 1

    if create_response.status_code != 201:
        print_api_failure(create_response, base_url, username, application_password)
        return 1

    try:
        created_post = create_response.json()
        created_id = created_post["id"]
    except (ValueError, KeyError, TypeError):
        print(f"Create HTTP status: {create_response.status_code}")
        print("Possible cause: WordPress created a response that did not contain a valid post ID")
        return 1

    print("Result: draft created; it was not published")
    print(f"Create HTTP status: {create_response.status_code}")
    print(f"Post ID: {created_id}")

    try:
        verification_response = request(
            session,
            "GET",
            f"{posts_endpoint}/{created_id}",
            auth,
            params={"context": "edit"},
        )
    except requests.exceptions.RequestException:
        print("Verification HTTP status: unavailable")
        print("Possible cause: the verification GET request could not be completed")
        return 1

    if not verification_response.ok:
        print_api_failure(
            verification_response, base_url, username, application_password
        )
        return 1

    try:
        verified_post = verification_response.json()
    except ValueError:
        print(f"Verification HTTP status: {verification_response.status_code}")
        print("Possible cause: the verification response was not valid JSON")
        return 1

    verified = print_post_verification(
        "Verification", verification_response, verified_post, base_url
    )
    print(f"Final draft verification: {'PASS' if verified else 'FAIL'}")
    return 0 if verified else 1


if __name__ == "__main__":
    raise SystemExit(main())
