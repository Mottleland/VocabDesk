"""Run with python -m tests.gui_smoke on an interactive desktop."""
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from vocab_desk.config import load_config
from vocab_desk.database import Database
from vocab_desk.main_window import MainWindow


class WindowTest(unittest.TestCase):
    def test_window(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Database(Path(folder) / "test.db")
            root = tk.Tk()
            try:
                root.geometry("380x520")
                win = MainWindow(root, db, load_config(Path(folder) / "config.json"))
                root.update()
                print("List height", win.tree.winfo_height(), "at 380x520")
                self.assertGreater(win.tree.winfo_height(), 48)
                for value in (True, False, True):
                    win.topmost.set(value)
                    win.pin()
                    root.update()
                    self.assertEqual(bool(root.attributes("-topmost")), value)
                root.geometry("500x700+50+50")
                root.update()
                self.assertGreater(win.tree.winfo_height(), 200)
                win.word.set("hello")
                with patch("vocab_desk.main_window.translate", return_value="你好"):
                    win.query_button.invoke()
                    self.assertTrue(win.query_button.instate(["disabled"]))
                    root.after(350, root.quit)
                    root.mainloop()
                self.assertEqual(win.fields(), ("hello", "你好"))
                self.assertFalse(win.rows)
                win.meaning.insert("end", "世界" * 500)
                win.save()
                key, = win.rows
                win.keyword.set("世界")
                self.assertIn(key, win.rows)
                win.keyword.set("none")
                self.assertFalse(win.rows)
                self.assertEqual(str(win.count.cget("text")), "1")
                win.keyword.set("")
                win.word.set("HELLO")
                win.meaning.insert("end", "重复")
                with patch("tkinter.messagebox.askyesno", return_value=True) as ask:
                    win.save()
                    ask.assert_called_once()
                self.assertEqual(win.fields()[1], "你好" + "世界" * 500)
                win.word.set("hi")
                win.save()
                win.language.set("法语")
                win.switch()
                self.assertFalse(win.rows)
                win.language.set("英语")
                win.switch()
                win.tree.selection_set(key)
                win.edit()
                self.assertEqual(win.fields()[0], "hi")
                with patch("tkinter.messagebox.askyesno", side_effect=[False, True]):
                    win.delete()
                    self.assertTrue(win.rows)
                    win.delete()
                    self.assertFalse(win.rows)
                win.word.set("test")
                with patch("vocab_desk.main_window.translate", return_value="测试"):
                    win.query()
                    win.meaning.insert("end", "手动输入")
                    root.after(350, root.quit)
                    root.mainloop()
                self.assertEqual(win.fields()[1], "手动输入")
            finally:
                root.destroy()
                db.close()


if __name__ == "__main__":
    unittest.main()
