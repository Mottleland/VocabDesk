from datetime import datetime
from itertools import groupby
from pathlib import Path
import random
import sqlite3
import unicodedata

from .config import LANGUAGES


def normalize(word):
    return unicodedata.normalize("NFKC", word).strip().casefold()


def now():
    return datetime.now().isoformat()


class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.conn = sqlite3.connect(path, timeout=2)
        self.conn.row_factory = sqlite3.Row
        self.conn.create_function("normalize", 1, normalize)
        self.conn.execute("PRAGMA foreign_keys=ON")
        try:
            self._initialize()
        except Exception:
            self.close()
            raise

    def close(self):
        self.conn.close()

    def _backup(self):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup = self.path.with_name(f"{self.path.stem}.before-v1-{stamp}.db")
        # A separate reader sees the committed snapshot under our reserved write lock.
        reader = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        try:
            target = sqlite3.connect(backup)
            try:
                reader.backup(target)
                if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise sqlite3.DatabaseError("备份完整性校验失败")
            finally:
                target.close()
        finally:
            reader.close()

    def _initialize(self):
        c = self.conn
        with c:
            c.execute("BEGIN IMMEDIATE")
            version = c.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise sqlite3.DatabaseError("数据库版本较新，请使用新版 Vocab Desk")
            columns = {r["name"] for r in c.execute("PRAGMA table_info(words)")}
            if columns and version == 0:
                self.path = self.path.resolve()
                self._backup()
            before = c.execute("SELECT count(*) FROM words").fetchone()[0] if columns else 0
            c.execute("""CREATE TABLE IF NOT EXISTS notebooks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                language_code TEXT NOT NULL, language_name TEXT NOT NULL,
                name TEXT NOT NULL, is_default INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                UNIQUE(language_code, name))""")
            c.execute("""CREATE UNIQUE INDEX IF NOT EXISTS idx_one_default_notebook_per_language
                         ON notebooks(language_code) WHERE is_default=1""")
            c.execute("""CREATE TABLE IF NOT EXISTS words (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                language_code TEXT NOT NULL, language_name TEXT NOT NULL,
                word TEXT NOT NULL, normalized_word TEXT NOT NULL, meaning_zh TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                UNIQUE(language_code, normalized_word))""")
            if "notebook_id" not in columns:
                c.execute("ALTER TABLE words ADD COLUMN notebook_id INTEGER REFERENCES notebooks(id)")
            if "review_count" not in columns:
                c.execute("ALTER TABLE words ADD COLUMN review_count INTEGER NOT NULL DEFAULT 0")
            if "last_reviewed_at" not in columns:
                c.execute("ALTER TABLE words ADD COLUMN last_reviewed_at TEXT")
            c.execute("CREATE INDEX IF NOT EXISTS idx_words_notebook_created ON words(notebook_id,created_at)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_words_notebook_review ON words(notebook_id,review_count)")
            languages = dict(c.execute("SELECT DISTINCT language_code,language_name FROM words"))
            languages.update({code: name for name, code in LANGUAGES.items()})
            stamp = now()
            for code, language in languages.items():
                c.execute("""INSERT INTO notebooks(language_code,language_name,name,is_default,created_at,updated_at)
                             SELECT ?,?,'默认单词本',1,?,? WHERE NOT EXISTS
                             (SELECT 1 FROM notebooks WHERE language_code=? AND is_default=1)""",
                          (code, language, stamp, stamp, code))
            c.execute("""UPDATE words SET notebook_id=(SELECT id FROM notebooks
                         WHERE language_code=words.language_code AND is_default=1)
                         WHERE notebook_id IS NULL""")
            valid = c.execute("""SELECT count(*) FROM words w JOIN notebooks n
                               ON w.notebook_id=n.id AND w.language_code=n.language_code""").fetchone()[0]
            if valid != before or c.execute("SELECT count(*) FROM words").fetchone()[0] != before:
                raise sqlite3.DatabaseError("词条数量或归属校验失败，已取消迁移")
            if version == 0:
                c.execute("PRAGMA user_version=1")

    def books(self, language):
        return self.conn.execute("""SELECT n.*,count(w.id) AS total FROM notebooks n
            LEFT JOIN words w ON w.notebook_id=n.id WHERE n.language_code=?
            GROUP BY n.id ORDER BY n.is_default DESC,n.created_at DESC,n.id DESC""",
            (LANGUAGES[language],)).fetchall()

    def default_id(self, language):
        return self.conn.execute("SELECT id FROM notebooks WHERE language_code=? AND is_default=1",
                                 (LANGUAGES[language],)).fetchone()[0]

    def _book(self, book_id, editable=False):
        row = self.conn.execute("SELECT * FROM notebooks WHERE id=?", (book_id,)).fetchone()
        if not row or (editable and row["is_default"]):
            raise ValueError("找不到单词本或默认单词本不可修改")
        return row

    def _name(self, code, name, exclude=-1):
        if not name.strip():
            raise ValueError("请输入单词本名称")
        if self.conn.execute("""SELECT 1 FROM notebooks WHERE language_code=?
                              AND normalize(name)=? AND id<>?""", (code, normalize(name), exclude)).fetchone():
            raise ValueError("该语言下已有同名单词本")
        return name.strip()

    def create_book(self, language, name):
        code = LANGUAGES[language]
        stamp = now()
        with self.conn:
            return self.conn.execute("""INSERT INTO notebooks
                (language_code,language_name,name,created_at,updated_at) VALUES(?,?,?,?,?)""",
                (code, language, self._name(code, name), stamp, stamp)).lastrowid

    def rename_book(self, book_id, name):
        with self.conn:
            book = self._book(book_id, True)
            name = self._name(book["language_code"], name, book_id)
            self.conn.execute("UPDATE notebooks SET name=?,updated_at=? WHERE id=?", (name, now(), book_id))

    def delete_book(self, book_id):
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            book = self._book(book_id, True)
            dest = self.default_id(book["language_name"])
            moved = self.conn.execute("UPDATE words SET notebook_id=? WHERE notebook_id=?", (dest, book_id))
            if moved.rowcount:
                self._touch(dest)
            self.conn.execute("DELETE FROM notebooks WHERE id=?", (book_id,))

    def _touch(self, book_id):
        self.conn.execute("UPDATE notebooks SET updated_at=? WHERE id=?", (now(), book_id))

    def add(self, language, word, meaning, notebook_id=None):
        book_id = notebook_id if notebook_id is not None else self.default_id(language)
        if self._book(book_id)["language_code"] != LANGUAGES[language]:
            raise ValueError("单词本语言不匹配")
        stamp = now()
        with self.conn:
            key = self.conn.execute("""
                INSERT INTO words (language_code, language_name, word,
                    normalized_word, meaning_zh, created_at, updated_at, notebook_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (LANGUAGES[language], language, word.strip(), normalize(word),
                  meaning.strip(), stamp, stamp, book_id)).lastrowid
            self._touch(book_id)
            return key

    def update(self, entry_id, word, meaning, notebook_id=None):
        with self.conn:
            result = self.conn.execute("""
                UPDATE words SET word=?, normalized_word=?, meaning_zh=?, updated_at=?
                WHERE id=? AND notebook_id=coalesce(?,notebook_id) RETURNING notebook_id
            """, (word.strip(), normalize(word), meaning.strip(), now(), entry_id, notebook_id)).fetchone()
            if not result:
                raise sqlite3.DatabaseError("词条已不存在，请刷新列表")
            self._touch(result[0])

    def delete(self, entry_id, notebook_id=None):
        with self.conn:
            row = self.conn.execute("""DELETE FROM words WHERE id=?
                AND notebook_id=coalesce(?,notebook_id) RETURNING notebook_id""",
                (entry_id, notebook_id)).fetchone()
            if row:
                self._touch(row[0])

    def duplicate(self, language, word):
        return self.conn.execute("""SELECT w.*, n.name AS book_name FROM words w
            JOIN notebooks n ON w.notebook_id=n.id WHERE w.language_code=? AND normalized_word=?""",
            (LANGUAGES[language], normalize(word))).fetchone()

    def count(self, language, notebook_id=None):
        return self.conn.execute("""SELECT count(*) FROM words WHERE language_code=?
                                 AND notebook_id=coalesce(?,notebook_id)""",
                                 (LANGUAGES[language], notebook_id)).fetchone()[0]

    def search(self, language, keyword="", notebook_id=None, oldest=False):
        key = normalize(keyword)
        rows = self.conn.execute("""
            SELECT * FROM words WHERE language_code=? AND notebook_id=coalesce(?,notebook_id)
            AND (instr(normalized_word, ?) OR instr(normalize(meaning_zh), ?))
            ORDER BY created_at DESC, id DESC
        """, (LANGUAGES[language], notebook_id, key, key)).fetchall()
        if oldest:
            rows.reverse()
        return rows

    def minimum(self, book_id):
        return self.conn.execute("SELECT min(review_count) FROM words WHERE notebook_id=?",
                                 (book_id,)).fetchone()[0]

    def review_words(self, book_id, requested_count, rng=random):
        """Freeze the round in ascending count order, shuffling only within ties."""
        if requested_count < 1:
            return []
        rows = self.conn.execute("""SELECT id,word,meaning_zh,coalesce(review_count,0) AS times
            FROM words WHERE notebook_id=? ORDER BY times,id""", (book_id,))
        selected = []
        for _, group in groupby(rows, key=lambda row: row["times"]):
            candidates = list(group)
            rng.shuffle(candidates)
            selected.extend(candidates[:requested_count - len(selected)])
            if len(selected) == requested_count:
                break
        return selected

    def complete(self, book_id, word_id, target):
        with self.conn:
            return self.conn.execute("""UPDATE words SET review_count=coalesce(review_count,0)+1,last_reviewed_at=?
                WHERE notebook_id=? AND id=? AND coalesce(review_count,0)=?""",
                (now(), book_id, word_id, target)).rowcount == 1
