import threading
from unittest.mock import call


from .gui_smoke import WindowCase
from vocab_desk.translator import TranslationError


class BatchWindowTest(WindowCase):
    def setUp(self):
        super().setUp()
        self.db.add("英语", "cat", "猫")
        self.db.create_book("英语", "阅读")
        self.win.open_book(self.db.books("英语")[1])
        self.w.caption.click()

    def start(self, words):
        self.w.word.setText(words)
        self.w.query_button.click()

    def test_batch(self):
        w = self.w
        self.start("apple, banana，cat, APPLE")
        self.assertFalse(w.secondary.isEnabled())
        self.wait()
        self.assertEqual(w.fields(), ("apple", "苹果"))
        self.assertEqual(self.db.count("英语"), 1)
        w.meaning.setPlainText("苹果树")
        w.save_button.click()
        w.save_button.click()
        self.assertEqual(w.fields(), ("banana", ""))
        self.wait()
        w.secondary.click()
        w.secondary.click()
        self.wait()
        self.assertIn("默认单词本", w.status.text())
        self.assertFalse(w.save_button.isEnabled())
        self.assertFalse(w.query_button.isEnabled())
        w.secondary.click()
        self.assertEqual(self.lookup.call_args_list, [call("apple","en"), call("banana","en")])
        self.assertEqual(self.db.duplicate("英语","cat")["meaning_zh"], "猫")
        row, = self.db.search("英语", notebook_id=w.book_id)
        self.assertEqual(row["meaning_zh"], "苹果树")
        self.assertIn("保存 1  跳过 2  重复 2  失败 0", w.status.text())

    def test_manual(self):
        w = self.w
        self.lookup.side_effect = TranslationError("离线")
        self.start("a,b,c")
        self.wait()
        w.save_button.click()
        self.assertEqual(w.batch.index, 0)
        w.meaning.setPlainText("手工")
        w.save_button.click()
        self.wait()
        w.secondary.click()
        self.wait()
        self.assertEqual(w.word.text(), "c")
        w.secondary.click()
        self.assertEqual(self.db.duplicate("英语", "a")["meaning_zh"], "手工")
        self.assertIn("失败 2", w.status.text())

    def test_cancel(self):
        self.confirm.side_effect = None
        self.confirm.return_value = False
        self.start("a,b")
        self.lookup.assert_not_called()
        self.assertEqual(self.w.fields(), ("a,b", ""))

    def test_stop_late_response(self):
        release = threading.Event()
        self.addCleanup(release.set)
        self.lookup.side_effect = lambda word, code: "旧结果" if word == "one" or release.wait(2) else ""
        self.start("one,two,three")
        self.wait()
        self.w.save_button.click()
        self.w.stop.click()
        self.w.word.setText("new")
        release.set()
        self.wait()
        self.assertEqual(self.w.fields(), ("new", ""))
        self.assertEqual(self.db.count("英语"), 2)
        self.assertEqual(self.lookup.call_count, 2)

    def test_existing(self):
        self.db.add("英语", "a", "旧", self.w.book_id)
        self.start("a,b")
        self.w.query_button.click()
        self.assertEqual(self.w.fields(), ("a", "旧"))
        self.w.meaning.setPlainText("新")
        self.w.save_button.click()
        self.wait()
        self.w.stop.click()
        self.assertEqual(self.db.duplicate("英语","a")["meaning_zh"], "新")
        self.w.word.setText("cat")
        self.w.meaning.setPlainText("冲突")
        self.w.save_button.click()
        self.assertIn("默认单词本", self.w.status.text())
        self.assertEqual(self.db.duplicate("英语","cat")["meaning_zh"], "猫")
