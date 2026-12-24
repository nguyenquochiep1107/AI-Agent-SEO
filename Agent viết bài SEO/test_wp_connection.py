"""Read-only WordPress REST API connection check.

This script only sends GET /wp-json/wp/v2/users/me?context=edit.
It never prints credentials, environment-file contents, headers, or response bodies.
"""

from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv


REQUEST_TIMEOUT_SECONDS = 15


def _load_credentials() -> tuple[str, str, str]:
    """Load and validate required values from the project .env file."""
    dotenv_path = Path(__file__).resolve().with_name(".env")
    if not dotenv_path.is_file():
        raise RuntimeError(".env file was not found in the project directory")

    load_dotenv(dotenv_path=dotenv_path, override=True)

    import os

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


def _possible_cause(status_code: int) -> str:
    causes = {
        401: "invalid WordPress username or Application Password, or Application Passwords are disabled",
        403: "the account lacks permission, or a security plugin/server rule is blocking the REST API",
        404: "the site URL or REST API path may be incorrect, or the REST API may be disabled",
        429: "the server is rate-limiting requests",
    }
    if status_code in causes:
        return causes[status_code]
    if 500 <= status_code <= 599:
        return "a server-side WordPress or hosting error occurred"
    return "the WordPress REST API returned an unexpected HTTP response"


def _safe_message(response: requests.Response, username: str, application_password: str) -> tuple[str, str]:
    """Return only sanitized WordPress error fields, never the response body."""
    try:
        payload = response.json()
    except ValueError:
        return "unavailable", "WordPress returned a response that was not valid JSON"

    code = str(payload.get("code") or "unavailable")
    message = str(payload.get("message") or "unavailable")
    for secret in (username, application_password):
        if secret:
            message = message.replace(secret, "[redacted]")
    return code, message


def main() -> int:
    try:
        base_url, username, application_password = _load_credentials()
    except RuntimeError as exc:
        print("HTTP status: unavailable (request not sent)")
        print(f"Possible cause: {exc}")
        return 1

    endpoint = f"{base_url}/wp-json/wp/v2/users/me"

    try:
        response = requests.get(
            endpoint,
            params={"context": "edit"},
            auth=(username, application_password),
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.exceptions.SSLError:
        print("HTTP status: unavailable (request not completed)")
        print("Possible cause: TLS/SSL certificate verification failed")
        return 1
    except requests.exceptions.Timeout:
        print("HTTP status: unavailable (request timed out)")
        print("Possible cause: the site did not respond within the timeout")
        return 1
    except requests.exceptions.ConnectionError:
        print("HTTP status: unavailable (connection failed)")
        print("Possible cause: DNS, network, firewall, or hosting connectivity issue")
        return 1
    except requests.exceptions.RequestException:
        print("HTTP status: unavailable (request failed)")
        print("Possible cause: an HTTPS request error occurred")
        return 1

    if not response.ok:
        print(f"HTTP status: {response.status_code}")
        code, message = _safe_message(response, username, application_password)
        print(f"WordPress code: {code}")
        print(f"WordPress message: {message}")
        print(f"Possible cause: {_possible_cause(response.status_code)}")
        return 1

    try:
        user = response.json()
    except ValueError:
        print(f"HTTP status: {response.status_code}")
        print("Possible cause: WordPress returned a response that was not valid JSON")
        return 1

    roles = user.get("roles", [])
    if isinstance(roles, list):
        role_text = ", ".join(str(role) for role in roles)
    else:
        role_text = str(roles)

    print(f"HTTP status: {response.status_code}")
    print(f"User ID: {user.get('id', 'unknown')}")
    print(f"Username: {user.get('username', 'unknown')}")
    print(f"Role: {role_text or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
