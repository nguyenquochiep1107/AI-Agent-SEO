import http.client
import json
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from seo_agent.wordpress_post_writer import WordPressPostWriteTest


class FakeResponse:
    def __init__(self, payload, *, raw=False, status=200, url=""):
        self.payload = payload.encode("utf-8") if raw else json.dumps(payload).encode("utf-8")
        self.status = status
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload

    def getcode(self):
        return self.status

    def geturl(self):
        return self.url


class FakeRequest:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def open(self, request, timeout):
        self.calls.append((request.method, request.full_url, request.data))
        if not request.full_url.startswith("https://fuwa.com.vn/wp-json/"):
            content = self.responses["post"].get("content", {}).get("raw", "")
            return FakeResponse(
                f"<html><body><article>{content}</article></body></html>",
                raw=True,
                url=request.full_url,
            )
        if request.data:
            payload = json.loads(request.data.decode("utf-8"))
            post = self.responses["post"].copy()
            post["content"] = {"raw": payload["content"], "rendered": payload["content"]}
            self.responses["post"] = post
            return FakeResponse(post)
        return FakeResponse(self.responses["list"] if request.full_url.endswith("context=view") else self.responses["post"])


class TimeoutAfterWriteRequest(FakeRequest):
    """Simulate a committed POST whose response times out."""

    def open(self, request, timeout):
        if request.data:
            payload = json.loads(request.data.decode("utf-8"))
            post = self.responses["post"].copy()
            post["content"] = {"raw": payload["content"], "rendered": payload["content"]}
            self.responses["post"] = post
            self.calls.append((request.method, request.full_url, request.data))
            raise self.lost_response_error()
        return super().open(request, timeout)

    @staticmethod
    def lost_response_error():
        return TimeoutError("response lost after commit")


class IncompleteReadAfterWriteRequest(TimeoutAfterWriteRequest):
    """Simulate a committed POST whose response body is cut off mid-read."""

    @staticmethod
    def lost_response_error():
        return http.client.IncompleteRead(b"partial body")


class StalePublicRequest(FakeRequest):
    """Return a stale public page while REST reflects the candidate."""

    def open(self, request, timeout):
        if not request.full_url.startswith("https://fuwa.com.vn/wp-json/"):
            self.calls.append((request.method, request.full_url, request.data))
            return FakeResponse("<html><body>stale public cache</body></html>", raw=True, url=request.full_url)
        return super().open(request, timeout)


class WordPressPostWriteTests(unittest.TestCase):
    @staticmethod
    def digest(value):
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    @staticmethod
    def make_env(directory):
        env = Path(directory) / ".env"
        env.write_text(
            "WP_BASE_URL=https://fuwa.com.vn\nWP_USERNAME=reader\nWP_APPLICATION_PASSWORD=secret\n",
            encoding="utf-8",
        )
        return env

    def test_write_test_requires_explicit_confirmation(self):
        with TemporaryDirectory() as directory:
            env = self.make_env(directory)
            with self.assertRaises(RuntimeError):
                WordPressPostWriteTest(env).run(
                    url="https://fuwa.com.vn/example-post/",
                    output_dir=Path(directory) / "out",
                    confirmation=False,
                )

    def test_resolve_requires_exact_permalink_match(self):
        with TemporaryDirectory() as directory:
            writer = WordPressPostWriteTest(self.make_env(directory))
            fake = FakeRequest({
                "list": [{"id": 19552, "link": "https://fuwa.com.vn/other-post/"}],
                "post": {},
            })
            writer.opener = fake
            with self.assertRaisesRegex(RuntimeError, "đúng một Post"):
                writer.resolve_post_id("https://fuwa.com.vn/example-post/")

    def test_content_write_without_matching_approval_makes_no_post(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            env = self.make_env(directory)
            candidate = "<p>Candidate content that is not approved</p>"
            candidate_path = root / "candidate.html"
            candidate_path.write_text(candidate, encoding="utf-8")
            approval_path = root / "approval.json"
            approval_path.write_text(json.dumps({
                "status": "OWNER_APPROVED",
                "url": "https://fuwa.com.vn/example-post/",
                "post_id": 19552,
                "candidate_sha256": self.digest("<p>Different approved content</p>"),
                "original_sha256": self.digest("<p>Original</p>"),
                "content_only": True,
                "write_fields": ["content"],
            }), encoding="utf-8")
            audit_path = root / "audit.json"
            audit_path.write_text(json.dumps({
                "status": "PASS",
                "url": "https://fuwa.com.vn/example-post/",
                "post_id": 19552,
                "candidate_sha256": self.digest("<p>Different approved content</p>"),
                "original_sha256": self.digest("<p>Original</p>"),
                "write_fields": ["content"],
                "checks": {"identity": True},
            }), encoding="utf-8")
            fake = FakeRequest({"list": [], "post": {}})
            writer = WordPressPostWriteTest(env)
            writer.opener = fake
            with self.assertRaisesRegex(RuntimeError, "Approval không khớp"):
                writer.write_content(
                    url="https://fuwa.com.vn/example-post/",
                    candidate_path=candidate_path,
                    approval_path=approval_path,
                    audit_path=audit_path,
                    output_dir=root / "write",
                    confirmation=True,
                    expected_before_sha256=self.digest("<p>Original</p>"),
                )
            self.assertEqual([call for call in fake.calls if call[0] == "POST"], [])

    def test_write_test_saves_backup_and_only_writes_content(self):
        with TemporaryDirectory() as directory:
            env = Path(directory) / ".env"
            env.write_text(
                "WP_BASE_URL=https://fuwa.com.vn\nWP_USERNAME=reader\nWP_APPLICATION_PASSWORD=secret\n",
                encoding="utf-8",
            )
            fake = FakeRequest({
                "list": [{"id": 19552, "link": "https://fuwa.com.vn/example-post/"}],
                "post": {
                    "id": 19552,
                    "type": "post",
                    "status": "publish",
                    "slug": "example-post",
                    "link": "https://fuwa.com.vn/example-post/",
                    "title": {"raw": "Example"},
                    "content": {"raw": "<p>Original</p>", "rendered": "<p>Original</p>"},
                },
            })
            writer = WordPressPostWriteTest(env)
            writer.opener = fake
            receipt = writer.run(
                url="https://fuwa.com.vn/example-post/",
                output_dir=Path(directory) / "out",
                confirmation=True,
            )
            self.assertEqual(receipt["status"], "WRITE_TEST_VERIFIED")
            self.assertTrue((Path(directory) / "out" / "before.json").is_file())
            write_calls = [call for call in fake.calls if call[0] == "POST"]
            self.assertEqual(len(write_calls), 1)
            self.assertEqual(json.loads(write_calls[0][2].decode("utf-8")).keys(), {"content"})

    def test_content_write_requires_matching_approval_and_independent_audit(self):
        with TemporaryDirectory() as directory:
            env = self.make_env(directory)
            root = Path(directory)
            original = "<p>Original</p>"
            candidate = "<p>Approved candidate with verified public readback</p>"
            candidate_path = root / "candidate.html"
            candidate_path.write_text(candidate, encoding="utf-8")
            approval_path = root / "approval.json"
            approval_path.write_text(json.dumps({
                "status": "OWNER_APPROVED",
                "url": "https://fuwa.com.vn/example-post/",
                "post_id": 19552,
                "candidate_sha256": self.digest(candidate),
                "original_sha256": self.digest(original),
                "content_only": True,
                "write_fields": ["content"],
            }), encoding="utf-8")
            audit_path = root / "audit.json"
            audit_path.write_text(json.dumps({
                "status": "PASS",
                "url": "https://fuwa.com.vn/example-post/",
                "post_id": 19552,
                "candidate_sha256": self.digest(candidate),
                "original_sha256": self.digest(original),
                "write_fields": ["content"],
                "checks": {"identity": True, "content_only": True},
            }), encoding="utf-8")
            fake = FakeRequest({
                "list": [{"id": 19552, "link": "https://fuwa.com.vn/example-post/"}],
                "post": {
                    "id": 19552, "type": "post", "status": "publish", "slug": "example-post",
                    "link": "https://fuwa.com.vn/example-post/", "title": {"raw": "Example"},
                    "content": {"raw": original, "rendered": original},
                },
            })
            writer = WordPressPostWriteTest(env)
            writer.opener = fake
            receipt = writer.write_content(
                url="https://fuwa.com.vn/example-post/",
                candidate_path=candidate_path,
                approval_path=approval_path,
                audit_path=audit_path,
                output_dir=root / "write",
                confirmation=True,
                expected_before_sha256=self.digest(original),
            )
            self.assertEqual(receipt["status"], "CONTENT_WRITE_VERIFIED")
            self.assertTrue(receipt["approval_verified"])
            self.assertTrue(receipt["independent_audit_verified"])
            self.assertTrue(receipt["public_get_verified"])
            self.assertEqual(receipt["public_http_status"], 200)
            self.assertFalse(receipt["reconciled_after_timeout"])
            posts = [call for call in fake.calls if call[0] == "POST"]
            self.assertEqual(len(posts), 1)
            self.assertEqual(set(json.loads(posts[0][2].decode("utf-8"))), {"content"})

    def test_content_write_reconciles_timeout_without_retrying_post(self):
        self._assert_lost_response_reconciled(TimeoutAfterWriteRequest)

    def test_content_write_reconciles_incomplete_read_without_retrying_post(self):
        self._assert_lost_response_reconciled(IncompleteReadAfterWriteRequest)

    def _assert_lost_response_reconciled(self, request_cls):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            env = self.make_env(directory)
            original = "<p>Original content before timeout</p>"
            candidate = "<p>Candidate content reconciled after timeout</p>"
            candidate_path = root / "candidate.html"
            candidate_path.write_text(candidate, encoding="utf-8")
            bundle = {
                "status": "AUTO_APPROVED_POLICY",
                "auto_policy": True,
                "policy_version": "agent2-auto-publish-v1",
                "url": "https://fuwa.com.vn/example-post/",
                "post_id": 19552,
                "candidate_sha256": self.digest(candidate),
                "original_sha256": self.digest(original),
                "content_only": True,
                "write_fields": ["content"],
            }
            approval_path = root / "approval.json"
            approval_path.write_text(json.dumps(bundle), encoding="utf-8")
            audit_path = root / "audit.json"
            audit_path.write_text(json.dumps({**bundle, "status": "PASS", "checks": {"identity": True}}), encoding="utf-8")
            fake = request_cls({
                "list": [{"id": 19552, "link": "https://fuwa.com.vn/example-post/"}],
                "post": {
                    "id": 19552, "type": "post", "status": "publish", "slug": "example-post",
                    "link": "https://fuwa.com.vn/example-post/", "title": {"raw": "Example"},
                    "content": {"raw": original, "rendered": original},
                },
            })
            writer = WordPressPostWriteTest(env)
            writer.opener = fake
            receipt = writer.write_content(
                url="https://fuwa.com.vn/example-post/",
                candidate_path=candidate_path,
                approval_path=approval_path,
                audit_path=audit_path,
                output_dir=root / "write",
                confirmation=True,
                expected_before_sha256=self.digest(original),
            )
            self.assertTrue(receipt["reconciled_after_timeout"])
            self.assertEqual(receipt["approval_type"], "AUTO_APPROVED_POLICY")
            self.assertEqual(len([call for call in fake.calls if call[0] == "POST"]), 1)

    def test_public_verification_failure_restores_backup(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            env = self.make_env(directory)
            original = "<p>Original content before stale public view</p>"
            candidate = "<p>Candidate content that should be restored after public failure</p>"
            candidate_path = root / "candidate.html"
            candidate_path.write_text(candidate, encoding="utf-8")
            bundle = {
                "status": "OWNER_APPROVED",
                "url": "https://fuwa.com.vn/example-post/",
                "post_id": 19552,
                "candidate_sha256": self.digest(candidate),
                "original_sha256": self.digest(original),
                "content_only": True,
                "write_fields": ["content"],
            }
            approval_path = root / "approval.json"
            approval_path.write_text(json.dumps(bundle), encoding="utf-8")
            audit_path = root / "audit.json"
            audit_path.write_text(json.dumps({**bundle, "status": "PASS", "checks": {"identity": True}}), encoding="utf-8")
            fake = StalePublicRequest({
                "list": [{"id": 19552, "link": "https://fuwa.com.vn/example-post/"}],
                "post": {
                    "id": 19552, "type": "post", "status": "publish", "slug": "example-post",
                    "link": "https://fuwa.com.vn/example-post/", "title": {"raw": "Example"},
                    "content": {"raw": original, "rendered": original},
                },
            })
            writer = WordPressPostWriteTest(env)
            writer.opener = fake
            with self.assertRaisesRegex(RuntimeError, "candidate đã được khôi phục"):
                writer.write_content(
                    url="https://fuwa.com.vn/example-post/",
                    candidate_path=candidate_path,
                    approval_path=approval_path,
                    audit_path=audit_path,
                    output_dir=root / "write",
                    confirmation=True,
                    expected_before_sha256=self.digest(original),
                )
            posts = [call for call in fake.calls if call[0] == "POST"]
            self.assertEqual(len(posts), 2)
            self.assertEqual(json.loads(posts[-1][2].decode("utf-8"))["content"], original)
            rollback = json.loads((root / "write" / "verification_rollback.json").read_text(encoding="utf-8"))
            self.assertEqual(rollback["status"], "VERIFICATION_FAILED_RESTORED")

    def test_rollback_refuses_to_overwrite_newer_content(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            env = self.make_env(directory)
            original = "<p>Original backup</p>"
            current = "<p>Changed by another editor</p>"
            backup = root / "before.json"
            backup.write_text(json.dumps({
                "id": 19552, "type": "post", "status": "publish", "slug": "example-post",
                "link": "https://fuwa.com.vn/example-post/", "title": {"raw": "Example"},
                "content": {"raw": original, "rendered": original},
            }), encoding="utf-8")
            fake = FakeRequest({"post": {
                "id": 19552, "type": "post", "status": "publish", "slug": "example-post",
                "link": "https://fuwa.com.vn/example-post/", "title": {"raw": "Example"},
                "content": {"raw": current, "rendered": current},
            }})
            writer = WordPressPostWriteTest(env)
            writer.opener = fake
            with self.assertRaisesRegex(RuntimeError, "không ghi đè chỉnh sửa mới"):
                writer.rollback(
                    backup_path=backup,
                    output_dir=root / "rollback",
                    confirmation=True,
                    expected_current_sha256=self.digest("<p>Published candidate</p>"),
                )
            self.assertEqual([call for call in fake.calls if call[0] == "POST"], [])

    def test_rollback_restores_backup_when_current_hash_matches(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            env = self.make_env(directory)
            original = "<p>Original backup</p>"
            current = "<p>Published candidate</p>"
            backup = root / "before.json"
            backup.write_text(json.dumps({
                "id": 19552, "type": "post", "status": "publish", "slug": "example-post",
                "link": "https://fuwa.com.vn/example-post/", "title": {"raw": "Example"},
                "content": {"raw": original, "rendered": original},
            }), encoding="utf-8")
            fake = FakeRequest({"post": {
                "id": 19552, "type": "post", "status": "publish", "slug": "example-post",
                "link": "https://fuwa.com.vn/example-post/", "title": {"raw": "Example"},
                "content": {"raw": current, "rendered": current},
            }})
            writer = WordPressPostWriteTest(env)
            writer.opener = fake
            receipt = writer.rollback(
                backup_path=backup,
                output_dir=root / "rollback",
                confirmation=True,
                expected_current_sha256=self.digest(current),
            )
            self.assertEqual(receipt["status"], "ROLLBACK_VERIFIED")
            self.assertEqual(receipt["restored_content_sha256"], self.digest(original))
            posts = [call for call in fake.calls if call[0] == "POST"]
            self.assertEqual(len(posts), 1)
            self.assertEqual(set(json.loads(posts[0][2].decode("utf-8"))), {"content"})


if __name__ == "__main__":
    unittest.main()
