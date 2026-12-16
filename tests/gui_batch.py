"""Windows GUI integration tests, offline and isolated from real vocabulary."""
import tempfile
import threading
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import call, patch

from vocab_desk.config import load_config
from vocab_desk.database import Database
from vocab_desk.main_window import MainWindow
from vocab_desk.translator import TranslationError


class BatchWindowTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Database(Path(folder.name) / "old.db")
        self.db.add("英语", "cat", "猫")
        self.db.close()
        self.db = Database(self.db.path)
        self.addCleanup(self.db.close)
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.geometry("380x520")
        self.w = MainWindow(self.root, self.db, load_config(Path(folder.name) / "config.json"))
        self.root.update()
        self.confirm = self.enterContext(patch("tkinter.messagebox.askokcancel", return_value=True))
        self.lookup = self.enterContext(patch("vocab_desk.main_window.translate", return_value="苹果"))

    def wait(self):
        deadline = time.monotonic() + 3
        while self.w.busy or self.w.guard:
            self.root.update()
            time.sleep(.01)
            self.assertLess(time.monotonic(), deadline)
        self.root.update()

    def start(self, words):
        self.w.word.set(words)
        self.w.query_button.invoke()

    def test_confirm_skip_existing_and_save(self):
        w = self.w
        self.start("apple, banana，cat, APPLE")
        self.assertTrue(w.languages.instate(["disabled"]))
        self.assertTrue(w.secondary.instate(["disabled"]))
        self.wait()
        self.assertEqual(w.fields(), ("apple", "苹果"))
        self.assertEqual(self.db.count("英语"), 1)
        self.assertEqual(self.lookup.call_args_list, [call("apple", "en")])
        w.meaning.insert("end", "树")
        w.save_button.invoke()
        w.save_button.invoke()
        self.assertEqual(w.fields(), ("banana", ""))
        self.assertEqual(self.db.duplicate("英语", "apple")["meaning_zh"], "苹果树")
        self.wait()
        w.secondary.invoke()
        w.secondary.invoke()
        self.wait()
        self.assertEqual(w.fields(), ("cat", ""))
        self.assertEqual(self.lookup.call_args_list, [call("apple", "en"), call("banana", "en")])
        self.assertTrue(w.save_button.instate(["disabled"]))
        self.assertGreater(w.stop.winfo_width(), 50)
        w.query_button.invoke()
        self.assertEqual(w.fields(), ("cat", "猫"))
        w.meaning.insert("end", "咪")
        w.secondary.invoke()
        self.assertEqual(self.db.duplicate("英语", "cat")["meaning_zh"], "猫")
        self.assertFalse(self.db.duplicate("英语", "banana"))
        self.assertIn("保存 1  跳过 2  重复 2  失败 0", w.status.get())
        self.assertIsNone(w.batch)

    def test_manual_and_failure(self):
        w = self.w
        self.lookup.side_effect = TranslationError("离线")
        self.start("a,b,c")
        self.wait()
        w.save_button.invoke()
        self.assertEqual(w.batch.index, 0)
        w.meaning.insert("end", "手工")
        w.save_button.invoke()
        self.wait()
        w.secondary.invoke()
        self.wait()
        self.assertEqual(w.word.get(), "c")
        w.secondary.invoke()
        self.assertEqual(self.db.duplicate("英语", "a")["meaning_zh"], "手工")
        self.assertIn("失败 2", w.status.get())

    def test_cancel_and_one(self):
        self.confirm.return_value = False
        self.start("a,b")
        self.lookup.assert_not_called()
        self.assertEqual(self.w.fields(), ("a,b", ""))
        self.start(" ,take off，")
        self.wait()
        self.lookup.assert_called_once_with("take off", "en")
        self.assertIsNone(self.w.batch)

    def test_old_phrase_and_explicit_update(self):
        key = self.db.add("英语", "Washington, D.C.", "华盛顿")
        self.w.load(self.db.duplicate("英语", "Washington, D.C."))
        self.w.meaning.insert("end", "特区")
        self.w.save_button.invoke()
        self.assertEqual(self.w.rows[str(key)]["meaning_zh"], "华盛顿特区")
        self.start("cat,dog")
        self.lookup.assert_not_called()
        self.w.query_button.invoke()
        self.w.meaning.insert("end", "咪")
        self.w.save_button.invoke()
        self.wait()
        self.w.stop.invoke()
        self.assertEqual(self.db.duplicate("英语", "cat")["meaning_zh"], "猫咪")
        self.assertEqual(self.db.count("英语"), 2)

    def test_stop_during_lookup(self):
        release = threading.Event()
        self.addCleanup(release.set)

        def slow(word, code):
            if word == "two":
                release.wait(3)
            return "旧结果"

        self.lookup.side_effect = slow
        self.start("one,two,three")
        self.wait()
        self.w.save_button.invoke()
        self.w.stop.invoke()
        self.w.word.set("new")
        release.set()
        self.root.after(250, self.root.quit)
        self.root.mainloop()
        self.assertEqual(self.w.fields(), ("new", ""))
        self.assertEqual(self.db.count("英语"), 2)
        self.assertIsNotNone(self.db.duplicate("英语", "one"))
        self.assertEqual(self.lookup.call_count, 2)
        self.assertFalse(self.w.languages.instate(["disabled"]))


if __name__ == "__main__":
    unittest.main()
