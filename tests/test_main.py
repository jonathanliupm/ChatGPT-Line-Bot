import os
import unittest
from unittest.mock import patch

os.environ.setdefault("LINE_CHANNEL_SECRET", "test-secret")
os.environ.setdefault("LINE_CHANNEL_ACCESS_TOKEN", "test-token")

import main  # noqa: E402


class HealthAndSignatureTest(unittest.TestCase):
    def setUp(self):
        self.client = main.app.test_client()

    def test_health(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok"})

    def test_callback_rejects_bad_signature(self):
        response = self.client.post(
            "/callback",
            data='{"events":[]}',
            headers={"X-Line-Signature": "invalid", "Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 400)


class AllowlistAndCommandTest(unittest.TestCase):
    def test_parse_allowed_ids(self):
        self.assertEqual(main.parse_allowed_ids(" Uaaa , Ubbb,,"), {"Uaaa", "Ubbb"})
        self.assertEqual(main.parse_allowed_ids(""), set())
        self.assertEqual(main.parse_allowed_ids(None), set())

    def test_myid_works_without_allowlist(self):
        with patch.dict(os.environ, {"ALLOWED_LINE_USER_IDS": ""}):
            self.assertIn("Ume", main.handle_text("Ume", "/myid"))

    def test_chat_disabled_until_allowlist_configured(self):
        with patch.dict(os.environ, {"ALLOWED_LINE_USER_IDS": ""}):
            reply = main.handle_text("Ume", "你好")
            self.assertIn("尚未設定白名單", reply)

    def test_non_allowlisted_user_is_refused(self):
        with patch.dict(os.environ, {"ALLOWED_LINE_USER_IDS": "Uowner"}):
            reply = main.handle_text("Ustranger", "你好")
            self.assertIn("不在白名單", reply)

    def test_clear_and_help_for_owner(self):
        with patch.dict(os.environ, {"ALLOWED_LINE_USER_IDS": "Uowner"}):
            self.assertIn("/myid", main.handle_text("Uowner", "/指令說明"))
            main._histories["Uowner"].append({"role": "user", "content": "hi"})
            self.assertIn("清除成功", main.handle_text("Uowner", "/清除"))
            self.assertNotIn("Uowner", main._histories)

    def test_chat_uses_openai_reply_and_keeps_history(self):
        with patch.dict(os.environ, {"ALLOWED_LINE_USER_IDS": "Uowner"}), patch.object(
            main, "get_openai_reply", return_value="你好，我是你的助理。"
        ) as mocked:
            reply = main.handle_text("Uowner", "你好")
            self.assertEqual(reply, "你好，我是你的助理。")
            mocked.assert_called_once_with("Uowner", "你好")

    def test_openai_failure_returns_friendly_message(self):
        with patch.dict(os.environ, {"ALLOWED_LINE_USER_IDS": "Uowner"}), patch.object(
            main, "get_openai_reply", side_effect=RuntimeError("secret detail")
        ):
            reply = main.handle_text("Uowner", "你好")
            self.assertIn("稍後再試", reply)
            self.assertNotIn("secret detail", reply)


if __name__ == "__main__":
    unittest.main()
