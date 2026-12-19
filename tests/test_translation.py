import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from vocab_desk import translation as tr
from vocab_desk.config import load_config, save_config
from vocab_desk.translator import TranslationError


KEY = "dummy-test-only"


def ai(provider, **options):
    return tr.TranslationService({"engine": "llm", "provider": provider,
                                  "profiles": {provider: options}})


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.open = self.enterContext(patch("vocab_desk.translation.build_opener")).return_value.open
        self.memory = self.enterContext(patch("vocab_desk.translator.translate", return_value="你好"))

    def respond(self, data):
        self.open.return_value = io.BytesIO(json.dumps(data).encode())

    def test_default_and_upgrade(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            for _ in range(2):
                config = load_config(path)
                service = tr.TranslationService(config.get("translation"))
                self.assertEqual(service.name, "MyMemory")
                self.assertEqual(service.translate("hello", "en"), "你好")
                save_config(path, language="法语", geometry="460x680+6+4", topmost=True)
        self.open.assert_not_called()

    def test_compatible(self):
        endpoints = {
            "qwen-sg": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
            "qwen-bj": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "groq": "https://api.groq.com/openai/v1",
            "deepseek": "https://api.deepseek.com",
            "openrouter": "https://openrouter.ai/api/v1",
            "custom": "https://example.org/v1",
        }
        for pid, base in endpoints.items():
            with self.subTest(provider=pid):
                svc = ai(pid) if pid != "custom" else ai(pid, base=base+"/chat/completions/", model="glm-x")
                self.respond({"choices": [{"message": {"content": [{"text": "苹果"}, {"text": "树"}]}}]})
                self.assertEqual(svc.translate("apple tree", "en", KEY), "苹果树")
                request = self.open.call_args.args[0]
                self.assertEqual(request.full_url, base + "/chat/completions")
                self.assertEqual(request.get_header("Authorization"), "Bearer " + KEY)
                self.assertEqual(request.get_method(), "POST")
                payload = json.loads(request.data)
                self.assertEqual(payload["model"], svc.profiles[pid].model)
                self.assertIn("apple tree", payload["messages"][1]["content"])
                self.assertEqual(payload["max_tokens"], 160)
                self.assertNotIn(KEY, str(payload))
                self.assertFalse(payload["stream"])

    def test_changed_profile(self):
        svc = ai("deepseek", model="other-id", base="https://example.org///", timeout=12, tokens=80)
        self.respond({"choices": [{"message": {"content": " 中文 "}}]})
        self.assertEqual(svc.translate("hola", "es", KEY), "中文")
        req = self.open.call_args.args[0]
        self.assertEqual(req.full_url, "https://example.org/chat/completions")
        self.assertEqual(self.open.call_args.kwargs["timeout"], 12)
        data = json.loads(req.data)
        self.assertEqual((data["model"], data["max_tokens"]), ("other-id", 80))
        self.assertIn("西班牙语", data["messages"][1]["content"])

    def test_gemini(self):
        self.respond({"candidates": [{"content": {"parts": [{"text": "隐藏", "thought": True},
                                                           {"text": "反"}, {"text": "叛"}]}}]})
        self.assertEqual(ai("gemini").translate("revolt", "en", KEY), "反叛")
        req = self.open.call_args.args[0]
        self.assertEqual(req.full_url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent")
        self.assertEqual(req.get_header("X-goog-api-key"), KEY)
        data = json.loads(req.data)
        self.assertIn("revolt", data["contents"][0]["parts"][0]["text"])
        self.assertEqual(data["generationConfig"]["maxOutputTokens"], 160)
        self.assertNotIn("messages", data)

    def test_batch_protocols(self):
        text = '[{"id":1,"word":"cat","meaning":"猫"},{"id":2,"word":"dog","meaning":"狗"}]'
        for pid in ("qwen-sg", "gemini"):
            self.open.reset_mock()
            self.respond({"choices": [{"message": {"content": text}}],
                          "candidates": [{"content": {"parts": [{"text": text}]}}]})
            result = ai(pid).translate_batch(["cat", "dog"], "en", KEY)
            self.assertEqual(result, {"cat": "猫", "dog": "狗"})
            self.open.assert_called_once()
            payload = json.loads(self.open.call_args.args[0].data)
            limit = payload.get("max_tokens") or payload["generationConfig"]["maxOutputTokens"]
            self.assertEqual(limit, 320)

    def test_gemini_spanish_structured_batch(self):
        text = json.dumps([{"id": "2", "word": " Padre ", "meaning": "父亲"},
                           {"id": "1", "word": "madre", "meaning": "母亲"}])
        self.respond({"candidates": [{"content": {"parts": [{"text": text}]}}]})
        result = ai("gemini").translate_batch(["madre", "padre"], "es", KEY)
        self.assertEqual(result, {"madre": "母亲", "padre": "父亲"})
        self.open.assert_called_once()
        config = json.loads(self.open.call_args.args[0].data)["generationConfig"]
        self.assertEqual(config["responseMimeType"], "application/json")
        self.assertEqual(config["responseJsonSchema"]["items"]["required"], ["id", "word", "meaning"])
        self.assertEqual(config["thinkingConfig"]["thinkingLevel"], "LOW")

    def test_gemini_cutoff_and_bad_ids(self):
        for text in ("", "[", '[{"id":1,"word":"padre"'):
            self.respond({"candidates": [{"finishReason": "MAX_TOKENS",
                                          "content": {"parts": [{"text": text}]}}]})
            with self.assertRaisesRegex(TranslationError, "Token"):
                ai("gemini").translate_batch(["padre", "madre"], "es", KEY)
        for index in ("1", 2, True):
            word = "madre" if index == "1" else "padre"
            raw = json.dumps([{"id": index, "word": word, "meaning": "错误"}])
            with self.assertRaisesRegex(TranslationError, "编号"):
                tr.parse_batch(raw, ["padre", "madre"])

    def test_incomplete_or_ambiguous_batch(self):
        words = ["a", "b", "c", "d"]
        raw = ('```json\n[{"id":2,"word":"b","meaning":"乙"},'
               '{"id":1,"word":"a","meaning":"甲"},{"id":1,"word":"a","meaning":"冲突"},'
               '{"id":3,"word":"d","meaning":"错位"},{"id":4,"word":"d","meaning":"截断')
        self.assertEqual(tr.parse_batch(raw, words), {"b":"乙"})
        for invalid in ("[]", "说明文字", '[{"id":2,"word":"a","meaning":"甲"}]'):
            with self.assertRaises(TranslationError):
                tr.parse_batch(invalid, words)

    def test_bad_responses(self):
        for pid, data in [("gemini", {"candidates": []}), ("gemini", {"promptFeedback": {"blockReason": "SAFETY"}}),
                          ("gemini", {"candidates": [{"finishReason": "SAFETY"}]}),
                          ("deepseek", {"choices": [{"message": {"content": KEY}}]}),
                          ("deepseek", {"choices": []}), ("deepseek", {"error": KEY})]:
            self.respond(data)
            with self.assertRaises(TranslationError) as error:
                ai(pid).translate("test", "en", KEY)
            self.assertNotIn(KEY, str(error.exception))

    def test_http_errors_no_retry_or_fallback(self):
        for status in [400, 401, 403, 404, 422, 429, 502, 302, None]:
            self.open.reset_mock()
            self.open.side_effect = HTTPError("https://example.org", status, KEY, {}, None) if status else TimeoutError(KEY)
            with self.assertRaises(TranslationError) as error:
                ai("deepseek").translate("test", "en", KEY)
            self.assertNotIn(KEY, str(error.exception))
            self.open.assert_called_once()
            self.memory.assert_not_called()

    def test_safe_network_diagnostics(self):
        for code, status, detail in [(503, "UNAVAILABLE", "繁忙"),
                                     (504, "DEADLINE_EXCEEDED", "网关"),
                                     (502, KEY, "网关"), (500, "INTERNAL", "内部错误")]:
            body = json.dumps({"error": {"status": status, "message": KEY}}).encode()
            self.open.side_effect = HTTPError("https://example.org", code, KEY,
                                              {"Content-Type": "application/json"}, io.BytesIO(body))
            with self.assertRaises(TranslationError) as caught:
                ai("gemini").translate("test", "en", KEY)
            message = str(caught.exception)
            self.assertIn(f"HTTP {code}", message)
            self.assertIn(detail, message)
            self.assertNotIn(KEY, message)
            if status != KEY:
                self.assertIn(status, message)
        self.open.side_effect = TimeoutError(KEY)
        with self.assertRaisesRegex(TranslationError, "响应超时"):
            ai("gemini").translate("test", "en", KEY)

    def test_key_store_unavailable(self):
        with patch("keyring.set_keyring", side_effect=RuntimeError(KEY)):
            with self.assertRaisesRegex(TranslationError, "凭据管理器"):
                ai("deepseek").translate("test", "en")
        self.open.assert_not_called()

    def test_endpoint_safety(self):
        for base in ["https://example.org?key=bad", "https://abc@example.org", "http://example.org"]:
            with self.assertRaises(TranslationError):
                ai("custom", base=base, model="model").translate("test", "en", KEY)
        self.assertNotEqual(tr.credential_id("deepseek", "https://example.org"), "deepseek")
        self.open.assert_not_called()
