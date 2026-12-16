import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from vocab_desk.batch import Batch, parse_words
from vocab_desk.database import Database


class BatchTests(unittest.TestCase):
    def test_parse(self):
        for text, words in [
            ("apple, banana, cat", ["apple", "banana", "cat"]),
            ("猫， 狗", ["猫", "狗"]),
            ("  a , take off，，b ,", ["a", "take off", "b"]),
            ("", []), ("  ，, ", []), (" , apple ，", ["apple"]),
        ]:
            with self.subTest(text=text):
                self.assertEqual(parse_words(text), words)

    def test_precheck(self):
        with TemporaryDirectory() as folder:
            db = Database(Path(folder) / "test.db")
            try:
                db.add("法语", "un", "一")
                db.add("英语", "two", "二")
                batch = Batch.prepare(db, "英语", parse_words("un, Two，ＴＷＯ,un,three"))
                self.assertEqual(batch.words, ["un", "Two", "three"])
                self.assertEqual(batch.repeats, 2)
                self.assertEqual(list(batch.existing), ["Two"])
                self.assertEqual(db.count("英语"), 1)
            finally:
                db.close()

    def test_final_failures(self):
        batch = Batch("英语", ["one", "two", "three"], {}, 0)
        batch.query_failed = True
        batch.advance(True)
        batch.query_failed = True
        batch.advance(False)
        batch.advance(False)
        self.assertEqual((batch.saved, batch.skipped, batch.failed), (1, 2, 1))
