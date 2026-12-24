from __future__ import annotations

import io
import inspect
import sys
import types
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import wordpress_oauth as oauth


class WordPressOAuthPreparationTests(unittest.TestCase):
    def test_authorization_url_uses_expected_site_and_least_privilege_scopes(self) -> None:
        url = oauth.build_authorization_url(state="unit-test-state", client_id="client-123")
        parsed = urlsplit(url)
        query = parse_qs(parsed.query)

        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "public-api.wordpress.com")
        self.assertEqual(parsed.path, "/oauth2/authorize")
        self.assertEqual(query["client_id"], ["client-123"])
        self.assertEqual(query["redirect_uri"], [oauth.REDIRECT_URI])
        self.assertEqual(query["response_type"], ["code"])
        self.assertEqual(query["scope"], ["sites posts media"])
        self.assertEqual(query["blog"], [str(oauth.EXPECTED_SITE_ID)])
        self.assertEqual(query["state"], ["unit-test-state"])
        self.assertNotIn("client_secret", url)
        self.assertNotIn("access_token", url)

    def test_callback_is_fixed_loopback_path(self) -> None:
        self.assertEqual(oauth.REDIRECT_URI, "http://localhost:8765/oauth/wordpress/callback")
        self.assertEqual(oauth.CALLBACK_PATH, "/oauth/wordpress/callback")
        self.assertEqual(oauth.CALLBACK_HOST, "127.0.0.1")
        self.assertEqual(oauth.CALLBACK_PORT, 8765)

    def test_least_privilege_management_scopes_are_defaulted(self) -> None:
        self.assertEqual(oauth.DEFAULT_SCOPES, ("sites", "posts", "media"))
        self.assertNotIn("global", oauth.DEFAULT_SCOPES)
        self.assertIn("media", oauth.DEFAULT_SCOPES)

    def test_configure_uses_masked_tkinter_dialog_without_getpass(self) -> None:
        prompt_source = inspect.getsource(oauth._prompt_client_secret)
        configure_source = inspect.getsource(oauth._configure)
        self.assertIn("import tkinter", prompt_source)
        self.assertIn('show="*"', prompt_source)
        self.assertIn('text="Dán"', prompt_source)
        self.assertIn('text="Lưu"', prompt_source)
        self.assertIn('text="Hủy"', prompt_source)
        self.assertNotIn("getpass", prompt_source + configure_source)

    def _run_prompt_with_fake_tk(self, scenario: str) -> tuple[object, str | None]:
        root_holder: dict[str, object] = {}

        class FakeTclError(Exception):
            pass

        class FakeRoot:
            def __init__(self) -> None:
                self.root = self
                root_holder["root"] = self
                self.commands: dict[str, object] = {}
                self.protocols: dict[str, object] = {}
                self.errors: list[tuple[str, str]] = []
                self.destroyed = False
                self.destroy_calls = 0
                self.entry_show = None
                self.string_var = None

            def title(self, _value: str) -> None:
                pass

            def resizable(self, _width: bool, _height: bool) -> None:
                pass

            def protocol(self, name: str, command: object) -> None:
                self.protocols[name] = command

            def bind(self, _event: str, _command: object) -> None:
                pass

            def clipboard_get(self) -> str:
                return "test-only-pasted-secret"

            def update_idletasks(self) -> None:
                pass

            def winfo_screenwidth(self) -> int:
                return 800

            def winfo_screenheight(self) -> int:
                return 600

            def winfo_width(self) -> int:
                return 400

            def winfo_height(self) -> int:
                return 180

            def geometry(self, _value: str) -> None:
                pass

            def grab_set(self) -> None:
                pass

            def destroy(self) -> None:
                self.destroy_calls += 1
                if self.destroyed:
                    raise FakeTclError("application has been destroyed")
                self.destroyed = True

            def winfo_exists(self) -> bool:
                raise AssertionError("winfo_exists must not be called after destroy")

            def mainloop(self) -> None:
                if scenario == "save_empty_then_save":
                    self.commands["Lưu"]()
                    self.string_var.set("test-only-secret")
                    self.commands["Lưu"]()
                elif scenario == "paste_then_save":
                    self.commands["Dán"]()
                    self.commands["Lưu"]()
                elif scenario == "cancel":
                    self.commands["Hủy"]()
                elif scenario == "window_close":
                    self.protocols["WM_DELETE_WINDOW"]()
                else:
                    raise AssertionError(f"unknown scenario: {scenario}")

        class FakeStringVar:
            def __init__(self, root: FakeRoot) -> None:
                self.root = root
                self.value = ""
                root.string_var = self

            def get(self) -> str:
                return self.value

            def set(self, value: str) -> None:
                self.value = value

        class FakeWidget:
            def __init__(self, master: object = None, **_kwargs: object) -> None:
                self.master = master
                self.root = master.root if master is not None else None

            def pack(self, **_kwargs: object) -> None:
                pass

        class FakeFrame(FakeWidget):
            pass

        class FakeLabel(FakeWidget):
            pass

        class FakeEntry(FakeWidget):
            def __init__(self, master: FakeWidget, *, textvariable: FakeStringVar, show: str, **kwargs: object) -> None:
                super().__init__(master, **kwargs)
                self.root.entry_show = show
                self.textvariable = textvariable

            def focus_set(self) -> None:
                pass

            def icursor(self, _position: object) -> None:
                pass

        class FakeButton(FakeWidget):
            def __init__(self, master: FakeWidget, *, text: str, command: object, **kwargs: object) -> None:
                super().__init__(master, **kwargs)
                self.root.commands[text] = command

        fake_messagebox = types.SimpleNamespace(
            showerror=lambda title, message, *, parent: parent.errors.append((title, message))
        )
        fake_tk = types.ModuleType("tkinter")
        fake_tk.TclError = FakeTclError
        fake_tk.Tk = FakeRoot
        fake_tk.StringVar = FakeStringVar
        fake_tk.Frame = FakeFrame
        fake_tk.Label = FakeLabel
        fake_tk.Entry = FakeEntry
        fake_tk.Button = FakeButton
        fake_tk.END = "end"
        fake_tk.messagebox = fake_messagebox

        with patch.dict(sys.modules, {"tkinter": fake_tk}):
            value = oauth._prompt_client_secret()
        return root_holder["root"], value

    def test_gui_save_rejects_empty_then_returns_secret_without_second_destroy(self) -> None:
        root, value = self._run_prompt_with_fake_tk("save_empty_then_save")
        self.assertEqual(value, "test-only-secret")
        self.assertEqual(root.errors, [("Client Secret", "Client Secret không được để trống.")])
        self.assertEqual(root.entry_show, "*")
        self.assertEqual(root.destroy_calls, 1)

    def test_gui_paste_button_returns_secret_without_exposing_it(self) -> None:
        root, value = self._run_prompt_with_fake_tk("paste_then_save")
        self.assertEqual(value, "test-only-pasted-secret")
        self.assertEqual(root.entry_show, "*")
        self.assertEqual(root.destroy_calls, 1)

    def test_gui_cancel_returns_none_without_traceback(self) -> None:
        root, value = self._run_prompt_with_fake_tk("cancel")
        self.assertIsNone(value)
        self.assertEqual(root.destroy_calls, 1)

    def test_gui_window_close_returns_none_without_traceback(self) -> None:
        root, value = self._run_prompt_with_fake_tk("window_close")
        self.assertIsNone(value)
        self.assertEqual(root.destroy_calls, 1)

    def test_configure_cancel_does_not_overwrite_existing_secret_or_config(self) -> None:
        with patch.object(oauth, "_prompt_client_secret", return_value=None) as prompt:
            with patch.object(oauth, "_write_protected_json") as write_secret:
                with patch.object(oauth, "_write_config") as write_config:
                    oauth._configure("152854")
        prompt.assert_called_once_with()
        write_secret.assert_not_called()
        write_config.assert_not_called()

    def test_verify_read_uses_site_specific_metadata_and_authenticated_draft_posts(self) -> None:
        class FakeResponse:
            def __init__(self, payload: dict[str, object], status: int = 200) -> None:
                self.payload = payload
                self.status = status

            def __enter__(self) -> "FakeResponse":
                return self

            def __exit__(self, *_args: object) -> None:
                pass

            def read(self, _limit: int) -> bytes:
                return __import__("json").dumps(self.payload).encode("utf-8")

        config = self._config()
        token = {"access_token": "test-only-token", "blog_id": str(oauth.EXPECTED_SITE_ID)}
        site_payload = {
            "ID": oauth.EXPECTED_SITE_ID,
            "URL": oauth.EXPECTED_SITE_URL,
            "user_can_manage": True,
            "capabilities": {"edit_posts": True, "publish_posts": True},
        }
        draft_payload = {"found": 0, "posts": []}
        responses = [FakeResponse(site_payload), FakeResponse(draft_payload)]
        requests = []

        def fake_urlopen(request: object, *, timeout: int) -> FakeResponse:
            del timeout
            requests.append(request)
            return responses.pop(0)

        with patch.object(oauth, "_load_config", return_value=config):
            with patch.object(oauth, "_load_token", return_value=token):
                with patch.object(oauth, "urlopen", side_effect=fake_urlopen):
                    with patch("sys.stdout", new_callable=io.StringIO) as output:
                        result = oauth._verify_read_only()

        self.assertEqual(result, 0)
        self.assertEqual(len(requests), 2)
        site_url = requests[0].full_url
        draft_url = requests[1].full_url
        self.assertIn("/rest/v1.1/sites/259284117", site_url)
        self.assertNotIn("/me/sites", site_url)
        self.assertEqual(parse_qs(urlsplit(draft_url).query)["status"], ["draft"])
        self.assertEqual(parse_qs(urlsplit(draft_url).query)["context"], ["edit"])
        self.assertEqual(requests[0].get_header("Authorization"), "Bearer test-only-token")
        self.assertEqual(requests[1].get_header("Authorization"), "Bearer test-only-token")
        self.assertIn("public metadata", output.getvalue())
        self.assertIn("CONNECTED_READ: PASS", output.getvalue())
        self.assertNotIn("test-only-token", output.getvalue())

    def test_verify_read_reports_safe_endpoint_status_and_error_code(self) -> None:
        endpoint = oauth.WORDPRESS_SITE_ENDPOINT_TEMPLATE.format(site=oauth.EXPECTED_SITE_ID)
        body = b'{"error":"authorization_required","error_description":"test-only-token"}'
        http_error = HTTPError(endpoint, 400, "Bad Request", {}, io.BytesIO(body))
        config = self._config()
        token = {"access_token": "test-only-token", "blog_id": str(oauth.EXPECTED_SITE_ID)}

        with patch.object(oauth, "_load_config", return_value=config):
            with patch.object(oauth, "_load_token", return_value=token):
                with patch.object(oauth, "urlopen", side_effect=http_error):
                    with self.assertRaises(oauth.OAuthError) as raised:
                        oauth._verify_read_only()

        message = str(raised.exception)
        self.assertIn(endpoint, message)
        self.assertIn("HTTP 400", message)
        self.assertIn("authorization_required", message)
        self.assertNotIn("test-only-token", message)

    def _config(self) -> dict[str, object]:
        return {
            "site_id": oauth.EXPECTED_SITE_ID,
            "site_url": oauth.EXPECTED_SITE_URL,
        }

    def _site(self, *, site_id: object = oauth.EXPECTED_SITE_ID, url: object = oauth.EXPECTED_SITE_URL) -> dict[str, object]:
        return {"ID": site_id, "URL": url}

    def test_site_id_correct_but_url_wrong_is_rejected(self) -> None:
        self.assertFalse(
            oauth._site_matches_expected(
                self._site(url="https://another-site.wordpress.com"),
                self._config(),
                {},
            )
        )

    def test_url_correct_but_site_id_wrong_is_rejected(self) -> None:
        self.assertFalse(
            oauth._site_matches_expected(
                self._site(site_id=999999999),
                self._config(),
                {},
            )
        )

    def test_token_for_another_blog_is_rejected(self) -> None:
        self.assertFalse(
            oauth._site_matches_expected(
                self._site(),
                self._config(),
                {"blog_id": 999999999},
            )
        )

    def test_id_url_and_token_blog_all_match(self) -> None:
        self.assertTrue(
            oauth._site_matches_expected(
                self._site(url="https://nepsongxanh.wordpress.com/"),
                self._config(),
                {"blog_id": str(oauth.EXPECTED_SITE_ID)},
            )
        )


if __name__ == "__main__":
    unittest.main()
