import sqlite3
import tempfile
import unittest
from pathlib import Path

from vocab_desk.database import Database
from vocab_desk.config import load_config, save_config


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "vocab.db"
        self.db = Database(self.path)
        self.addCleanup(self.db.close)

    def test_crud(self):
        key = self.db.add("英语", " Desk ", " 书桌 ")
        row, = self.db.search("英语")
        self.assertEqual((row["word"], row["meaning_zh"], row["language_code"],
                          row["language_name"]), ("Desk", "书桌", "en", "英语"))
        self.db.update(key, "table", "桌子")
        other = Database(self.path)
        self.addCleanup(other.close)
        updated, = other.search("英语")
        self.assertEqual((updated["id"], updated["word"], updated["meaning_zh"]),
                         (key, "table", "桌子"))
        self.assertEqual(updated["created_at"], row["created_at"])
        self.db.delete(key)
        self.assertEqual(other.search("英语"), [])

    def test_duplicates(self):
        key = self.db.add("英语", "Ａpple", "苹果")
        self.assertEqual(self.db.duplicate("英语", " APPLE ")["id"], key)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.add("英语", "apple", "其他")
        self.assertEqual(self.db.search("英语")[0]["meaning_zh"], "苹果")

    def test_language_search(self):
        self.db.add("英语", "red", "红色")
        self.db.add("西班牙语", "red", "网络")
        self.db.add("英语", "blue", "蓝色")
        for term in ["RE", "红"]:
            row, = self.db.search("英语", term)
            self.assertEqual(row["meaning_zh"], "红色")
        self.assertFalse(self.db.search("西班牙语", "红色"))
        self.assertFalse(self.db.search("英语", "%"))

    def test_config(self):
        path = self.path.with_suffix(".json")
        path.write_text("{")
        self.assertTrue(load_config(path)["topmost"])
        settings = dict(topmost=False, language="法语", geometry="500x600+10+20")
        save_config(path, **settings)
        self.assertEqual(load_config(path), settings)
