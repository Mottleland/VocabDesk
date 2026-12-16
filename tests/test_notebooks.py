import sqlite3
import tempfile
import unittest
from pathlib import Path
from random import Random

from vocab_desk.config import LANGUAGES
from vocab_desk.database import Database


class MigrationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "old.db"
        c = sqlite3.connect(self.path)
        c.execute("""CREATE TABLE words(id INTEGER PRIMARY KEY AUTOINCREMENT,
            language_code TEXT NOT NULL,language_name TEXT NOT NULL,word TEXT NOT NULL,
            normalized_word TEXT NOT NULL,meaning_zh TEXT NOT NULL,created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,UNIQUE(language_code,normalized_word))""")
        self.rows = [(8, "en", "英语", "RED", "red", "红", "2024-01-01", "2024-03-01"),
                     (23, "es", "西班牙语", "red", "red", "网络", "2024-01-02", "2024-02-03")]
        c.executemany("INSERT INTO words VALUES(?,?,?,?,?,?,?,?)", self.rows)
        c.commit()
        c.close()

    def test_upgrade_and_restart(self):
        for _ in range(2):
            db = Database(self.path)
            try:
                for original in self.rows:
                    row, = db.search(original[2])
                    self.assertEqual(tuple(row)[:8], original)
                    self.assertEqual(tuple(row)[8:], (db.default_id(original[2]), 0, None))
                self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], 1)
                self.assertEqual(sum(len(db.books(lang)) for lang in LANGUAGES), len(LANGUAGES))
            finally:
                db.close()
        backup, = self.path.parent.glob("old.before-*.db")
        c = sqlite3.connect(backup)
        self.assertEqual(c.execute("SELECT * FROM words ORDER BY id").fetchall(), self.rows)
        c.close()

    def test_rollback(self):
        c = sqlite3.connect(self.path)
        c.execute("""CREATE TRIGGER stop BEFORE UPDATE ON words
                     BEGIN SELECT RAISE(ABORT,'stop'); END""")
        c.close()
        with self.assertRaises(sqlite3.IntegrityError):
            Database(self.path)
        c = sqlite3.connect(self.path)
        self.assertEqual(c.execute("SELECT * FROM words ORDER BY id").fetchall(), self.rows)
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 0)
        self.assertEqual(c.execute("PRAGMA table_info(notebooks)").fetchall(), [])
        c.close()


class NotebookTests(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.addCleanup(self.db.close)
        self.default = self.db.default_id("英语")
        self.book = self.db.create_book("英语", "阅读")

    def test_management(self):
        db = self.db
        other = db.create_book("英语", "考试")
        db.create_book("法语", "阅读")
        self.assertEqual([r["id"] for r in db.books("英语")], [self.default, other, self.book])
        for name in [" 阅读 ", "  "]:
            with self.assertRaises(ValueError):
                db.create_book("英语", name)
        with self.assertRaises(ValueError):
            db.rename_book(other, "阅读")
        with self.assertRaises(ValueError):
            db.rename_book(self.default, "test")
        with self.assertRaises(ValueError):
            db.delete_book(self.default)
        with self.assertRaises(ValueError):
            db.add("法语", "test", "测试", other)
        db.rename_book(other, "随笔")
        self.assertEqual(db.books("英语")[1]["name"], "随笔")

    def test_move_retains_history(self):
        db = self.db
        key = db.add("英语", "desk", "书桌", self.book)
        self.assertTrue(db.complete(self.book, key, 0))
        old = dict(db.duplicate("英语", "desk"))
        db.delete_book(self.book)
        row, = db.search("英语", notebook_id=self.default)
        for field in row.keys():
            if field != "notebook_id":
                self.assertEqual(row[field], old[field])
        self.assertTrue(row["last_reviewed_at"])

    def test_sort_filter_and_duplicate(self):
        db = self.db
        a = db.add("英语", "red", "红", self.book)
        b = db.add("英语", "blue", "蓝", self.book)
        db.add("英语", "rose", "红色")
        db.update(a, "red", "红色", self.book)
        self.assertEqual(db.duplicate("英语", "ＲＥＤ")["book_name"], "阅读")
        with self.assertRaises(sqlite3.IntegrityError):
            db.add("英语", "RED", "覆盖")
        self.assertEqual(len(db.search("英语", "红", self.book)), 1)
        for oldest, ids in [(False, [b,a]), (True, [a,b])]:
            self.assertEqual([r["id"] for r in db.search("英语", "", self.book, oldest)], ids)

    def test_round_and_resume(self):
        db = self.db
        self.assertEqual(db.review_words(self.book, 20), [])
        ids = {db.add("英语", w, "测试", self.book) for w in ["one", "two", "three"]}
        db.add("英语", "four", "四")
        words = db.review_words(self.book, 20, Random(3))
        self.assertEqual({r["id"] for r in words}, ids)
        first = words[0]
        self.assertFalse(db.complete(self.default, first["id"], 0))
        self.assertTrue(db.complete(self.book, first["id"], 0))
        self.assertFalse(db.complete(self.book, first["id"], 0))
        ids.remove(first["id"])
        remaining = db.review_words(self.book, 2, Random(1))
        self.assertEqual({r["id"] for r in remaining}, ids)
        for row in remaining:
            db.complete(self.book, row["id"], 0)
        self.assertEqual(db.minimum(self.book), 1)
        key = db.add("英语", "new", "新", self.book)
        row, = db.review_words(self.book, 1, Random(2))
        self.assertEqual(row["id"], key)
        db.complete(self.book, key, 0)
        self.assertEqual(db.minimum(self.book), 1)
        self.assertEqual(db.minimum(self.default), 0)

    def test_sizes_and_shuffle(self):
        ids = [self.db.add("英语", str(i), "词", self.book) for i in range(64)]
        expected = ids.copy()
        Random(17).shuffle(expected)
        self.assertNotEqual(expected, ids)
        for count in (1, 7, 10, 20, 50, 64, 100):
            words = self.db.review_words(self.book, count, Random(17))
            self.assertEqual([r["id"] for r in words], expected[:count])

    def test_fill_in_count_order(self):
        for i, times in enumerate([2, 0, 1, 0, 1, 2, 0, 1]):
            key = self.db.add("英语", str(i), "词", self.book)
            for n in range(times):
                self.db.complete(self.book, key, n)
        for size in (2, 4, 7, 8):
            words = self.db.review_words(self.book, size, Random(10))
            self.assertEqual(len({w["id"] for w in words}), size)
            self.assertEqual([w["times"] for w in words], [0,0,0,1,1,1,2,2][:size])
