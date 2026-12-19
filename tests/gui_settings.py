import json
import threading
from unittest.mock import patch

from PySide6.QtWidgets import QLineEdit
from PySide6.QtTest import QTest

from tests.gui_smoke import WindowCase
from vocab_desk import translation as tr
from vocab_desk.config import load_config
from vocab_desk.settings import SettingsDialog
from vocab_desk.styles import prompt as real_prompt
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QPushButton
from vocab_desk.translator import TranslationError


class SettingsTests(WindowCase):
    def setUp(self):
        super().setUp()
        self.vault = {}
        self.store = self.enterContext(patch("vocab_desk.translation.credential", side_effect=self.credential))
        self.post = self.enterContext(patch("vocab_desk.translation.post", return_value={
            "choices": [{"message": {"content": "模拟译文"}}]}))
        self.secret = "temporary-fake-value"

    def credential(self, action, account, key=None):
        if action == "get":
            return self.vault.get(account, "")
        if action == "delete":
            del self.vault[account]
        else:
            self.vault[account] = key

    def settings(self):
        self.win.settings.click()
        dialog = self.app.activeModalWidget()
        self.assertIsInstance(dialog, SettingsDialog)
        dialog.engine.setCurrentIndex(1)
        return dialog

    def enable(self):
        dialog = self.settings()
        dialog.key.setText(self.secret)
        dialog.save.click()
        self.assertEqual(self.vault["qwen-sg"], self.secret)
        self.assertNotIn(self.secret, self.path.read_text(encoding="utf-8"))

    def test_credentials_profiles_and_delete(self):
        dialog = self.settings()
        self.assertFalse(dialog.more.isVisible())
        self.assertEqual(dialog.key.echoMode(), QLineEdit.Password)
        dialog.save.click()
        self.assertTrue(dialog.isVisible())
        dialog.region.setCurrentIndex(1)
        self.assertEqual(dialog.base.text(), tr.PRESETS["qwen-bj"].base)
        dialog.key.setText(self.secret)
        dialog.show_key.click()
        self.assertEqual(dialog.key.echoMode(), QLineEdit.Normal)
        dialog.advanced.click()
        dialog.model.setText("test-model")
        dialog.save.click()
        self.assertEqual(self.vault, {"qwen-bj": self.secret})
        self.win.close()
        self.assertNotIn(self.secret, self.path.read_text(encoding="utf-8"))
        cfg = load_config(self.path)["translation"]
        self.assertEqual(cfg["provider"], "qwen-bj")
        self.assertEqual(cfg["profiles"]["qwen-bj"]["model"], "test-model")
        self.win.show()
        dialog = self.settings()
        dialog.region.setCurrentIndex(0)
        self.assertFalse(dialog.key.text())
        dialog.region.setCurrentIndex(1)
        self.assertEqual(dialog.key.text(), self.secret)
        dialog.key.setText("changed-fake-value")
        dialog.save.click()
        self.assertEqual(self.vault["qwen-bj"], "changed-fake-value")
        dialog = self.settings()
        dialog.remove.click()
        self.assertFalse(self.vault)
        dialog.engine.setCurrentIndex(0)
        dialog.save.click()
        self.assertEqual(self.w.service.name, "MyMemory")

    def test_unavailable(self):
        self.store.side_effect = TranslationError(tr.KEY_ERROR)
        dialog = self.settings()
        dialog.key.setText(self.secret)
        dialog.save.click()
        self.assertIn("凭据管理器", dialog.status.text())
        self.assertFalse(self.path.exists())
        self.assertEqual(self.w.service.name, "MyMemory")
        dialog.reject()

    def test_connection_async_custom(self):
        dialog = self.settings()
        dialog.provider.setCurrentIndex(dialog.provider.findData("custom"))
        dialog.advanced.click()
        dialog.key.setText(self.secret)
        dialog.base.setText("https://example.org/v1/")
        dialog.model.setText("test-model")
        release = threading.Event()
        self.addCleanup(release.set)

        def response(*args):
            release.wait(2)
            return {"choices": [{"message": {"content": "成功"}}]}

        self.post.side_effect = response
        dialog.test.click()
        QTest.qWait(30)
        self.assertFalse(dialog.save.isEnabled())
        self.assertIn("正在测试", dialog.status.text())
        release.set()
        self.wait()
        self.assertIn("test-model", dialog.status.text())
        self.assertNotIn(self.secret, dialog.status.text())
        self.assertFalse(self.vault)
        self.assertFalse(self.path.exists())
        self.post.assert_called_once()
        dialog.save.click()
        self.assertEqual(self.w.service.provider, "custom")

    def test_all_books_and_batch(self):
        self.win.open_book(self.book)
        self.enable()
        w = self.w
        w.caption.click()
        self.post.return_value = {"choices": [{"message": {"content": json.dumps([
            {"id": 2, "word": "banana", "meaning": "香蕉"},
            {"id": 1, "word": "apple", "meaning": "苹果"}])}}]}
        w.word.setText("apple, banana, APPLE")
        w.query_button.click()
        self.wait()
        self.assertEqual(w.fields(), ("apple", "苹果"))
        payload = json.loads(self.post.call_args.args[2]["messages"][1]["content"])
        self.assertEqual(payload["items"], [{"id": 1, "word": "apple"}, {"id": 2, "word": "banana"}])
        self.assertEqual(self.db.count("英语"), 0)
        self.post.assert_called_once()
        w.save_button.click()
        self.wait()
        self.assertEqual(self.db.count("英语"), 1)
        self.assertEqual(w.fields(), ("banana", "香蕉"))
        self.post.assert_called_once()
        w.secondary.click()
        self.post.return_value = {"choices": [{"message": {"content": "你好"}}]}
        self.win.go_back()
        self.win.language.setCurrentText("法语")
        self.win.open_book(self.db.books("法语")[0])
        w.caption.click()
        w.word.setText("bonjour")
        w.query_button.click()
        self.wait()
        self.assertIn("法语", self.post.call_args.args[2]["messages"][1]["content"])
        self.assertNotIn("banana", json.dumps(self.post.call_args.args[2]))
        self.assertEqual(self.db.count("法语"), 0)
        self.lookup.assert_not_called()

    def test_partial_batch_no_extra_calls(self):
        self.enable()
        self.db.add("英语", "known", "旧释义")
        self.win.open_book(self.book)
        self.post.return_value = {"choices": [{"message": {"content":
            '[{"id":2,"word":"take off","meaning":"起飞"}]'}}]}
        w = self.w
        w.caption.click()
        w.word.setText("first, known, take off")
        w.query_button.click()
        self.wait()
        self.assertNotIn("known", self.post.call_args.args[2]["messages"][1]["content"])
        self.assertEqual(w.fields(), ("first", ""))
        w.meaning.setPlainText("第一")
        w.save_button.click()
        self.wait()
        self.assertFalse(w.save_button.isEnabled())
        w.secondary.click()
        self.wait()
        self.assertEqual(w.fields(), ("take off", "起飞"))
        w.save_button.click()
        self.post.assert_called_once()
        self.assertIn("失败 0", w.status.text())
        self.assertEqual(self.db.duplicate("英语", "known")["meaning_zh"], "旧释义")

    def test_failed_batch_no_retry(self):
        self.enable()
        self.win.open_book(self.book)
        self.post.side_effect = TranslationError("模拟失败")
        w = self.w
        w.caption.click()
        w.word.setText("a,b")
        w.query_button.click()
        self.wait()
        w.secondary.click()
        self.wait()
        w.secondary.click()
        self.post.assert_called_once()
        self.lookup.assert_not_called()
        self.assertIn("失败 2", w.status.text())
        self.assertEqual(self.confirm.call_count, 2)

    def test_retry_full_batch_after_timeout(self):
        self.enable()
        self.win.open_book(self.book)
        words = ["se llama"] + [f"word{i}" for i in range(1, 14)]
        data = [{"word": word, "id": i, "meaning": f"释义{i}"} for i, word in enumerate(words, 1)]
        self.post.side_effect = [TranslationError("网络连接或读取响应超时"),
                                 {"choices": [{"message": {"content": json.dumps(data)}}]}]
        self.confirm.side_effect = [True, True]
        w = self.w
        w.caption.click()
        w.word.setText(",".join(words))
        w.query_button.click()
        self.wait()
        self.assertEqual(self.post.call_count, 2)
        self.assertEqual(self.post.call_args_list[0], self.post.call_args_list[1])
        self.assertEqual(w.batch.words, words)
        self.assertEqual(w.batch.progress, "1/14")
        self.assertEqual(w.fields(), ("se llama", "释义1"))
        self.assertEqual(self.db.count("英语"), 0)
        w.save_button.click()
        self.wait()
        self.assertEqual(w.fields(), ("word1", "释义2"))
        self.assertEqual(self.post.call_count, 2)

    def test_retry_only_missing(self):
        self.enable()
        self.win.open_book(self.book)
        w = self.w
        self.confirm.side_effect = [True, True]
        self.post.side_effect = [
            {"choices": [{"message": {"content": '[{"id":1,"word":"a","meaning":"甲"},{"id":3,"word":"c","meaning":"丙"}]'}}]},
            {"choices": [{"message": {"content": '[{"id":1,"word":"b","meaning":"乙"}]'}}]}]
        w.caption.click()
        w.word.setText("a,b,c")
        w.query_button.click()
        self.wait()
        w.save_button.click()
        self.wait()
        self.assertEqual(w.fields(), ("b", "乙"))
        items = json.loads(self.post.call_args.args[2]["messages"][1]["content"])["items"]
        self.assertEqual(items, [{"id": 1, "word": "b"}])
        w.secondary.click()
        self.wait()
        self.assertEqual(w.fields(), ("c", "丙"))
        self.assertEqual(self.db.count("英语"), 1)

    def test_manual_dialog_preserves_all_words(self):
        self.enable()
        self.win.open_book(self.book)
        w = self.w
        words = ["se llama"] + [f"word{i}" for i in range(1, 14)]
        self.post.side_effect = TranslationError("模拟超时")
        buttons = {}

        def choose_manual():
            dialog = self.app.activeModalWidget()
            buttons.update({b.text(): b for b in dialog.findChildren(QPushButton)})
            if "手工录入" in buttons:
                buttons["手工录入"].click()
            else:
                dialog.reject()

        def answer(*args, **kwargs):
            if args[1] != "翻译失败":
                return True
            QTimer.singleShot(60, choose_manual)
            return real_prompt(*args, **kwargs)

        self.confirm.side_effect = answer
        w.caption.click()
        w.word.setText(",".join(words))
        w.query_button.click()
        self.wait()
        self.assertEqual(set(buttons), {"手工录入", "重试"})
        self.assertEqual(w.batch.words, words)
        w.meaning.setPlainText("名叫")
        w.save_button.click()
        self.wait()
        self.assertEqual(w.batch.progress, "2/14")
        self.assertEqual(w.fields(), ("word1", ""))
        self.assertEqual(self.db.duplicate("英语", "se llama")["meaning_zh"], "名叫")
        self.post.assert_called_once()
        self.assertEqual(self.confirm.call_count, 2)

    def test_stop_drops_late_ai_batch(self):
        self.enable()
        self.win.open_book(self.book)
        w = self.w
        release = threading.Event()
        self.addCleanup(release.set)

        def delayed(*args):
            release.wait(2)
            return {"choices": [{"message": {"content": '[{"id":1,"word":"a","meaning":"旧结果"}]'}}]}

        self.post.side_effect = delayed
        w.caption.click()
        w.word.setText("a,b")
        w.query_button.click()
        self.assertIn("320 Token", self.confirm.call_args.args[2])
        w.stop.click()
        w.word.setText("next")
        release.set()
        self.wait()
        self.assertEqual(w.fields(), ("next", ""))
        self.assertEqual(self.db.count("英语"), 0)
        self.post.assert_called_once()

    def test_no_request_for_existing_words(self):
        self.enable()
        self.db.add("英语", "a", "甲")
        self.db.add("英语", "b", "乙")
        self.win.open_book(self.book)
        w = self.w
        w.caption.click()
        w.word.setText("a,b")
        w.query_button.click()
        w.secondary.click()
        self.wait()
        w.secondary.click()
        self.post.assert_not_called()
        self.lookup.assert_not_called()

    def test_connection_failure_details(self):
        dialog = self.settings()
        dialog.provider.setCurrentIndex(dialog.provider.findData("gemini"))
        dialog.key.setText(self.secret)
        self.post.side_effect = TranslationError("HTTP 503 UNAVAILABLE · 服务暂不可用或繁忙，请稍后重试")
        dialog.test.click()
        self.wait()
        self.assertRegex(dialog.status.text(), r"HTTP 503 UNAVAILABLE.*\d+\.\d{2} 秒")
        self.assertNotIn(self.secret, dialog.status.text())
        self.post.assert_called_once()
        self.lookup.assert_not_called()
        dialog.reject()

    def test_failure_manual_override(self):
        self.enable()
        self.win.open_book(self.book)
        self.w.caption.click()
        self.w.word.setText("hello")
        self.post.side_effect = TranslationError("模拟错误")
        self.w.query_button.click()
        self.wait()
        self.lookup.assert_not_called()
        self.assertTrue(self.w.once.isVisible())
        self.w.once.click()
        self.wait()
        self.lookup.assert_called_once_with("hello", "en")
        self.assertEqual(self.w.service.engine, "llm")
