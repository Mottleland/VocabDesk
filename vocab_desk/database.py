from datetime import datetime
import sqlite3
import unicodedata

from .config import LANGUAGES


def normalize(word):
    return unicodedata.normalize("NFKC", word).strip().casefold()


class Database:
    def __init__(self, path):
        self.path = path
        self.conn = sqlite3.connect(path, timeout=1)
        self.conn.row_factory = sqlite3.Row
        self.conn.create_function("normalize", 1, normalize)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS words (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                language_code TEXT NOT NULL,
                language_name TEXT NOT NULL,
                word TEXT NOT NULL,
                normalized_word TEXT NOT NULL,
                meaning_zh TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(language_code, normalized_word)
            )
        """)

    def close(self):
        self.conn.close()

    def add(self, language, word, meaning):
        now = datetime.now().isoformat()
        with self.conn:
            return self.conn.execute("""
                INSERT INTO words (language_code, language_name, word,
                    normalized_word, meaning_zh, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (LANGUAGES[language], language, word.strip(), normalize(word),
                  meaning.strip(), now, now)).lastrowid

    def update(self, entry_id, word, meaning):
        with self.conn:
            result = self.conn.execute("""
                UPDATE words SET word=?, normalized_word=?, meaning_zh=?, updated_at=?
                WHERE id=?
            """, (word.strip(), normalize(word), meaning.strip(),
                  datetime.now().isoformat(), entry_id))
            if not result.rowcount:
                raise sqlite3.DatabaseError("词条已不存在，请刷新列表")

    def delete(self, entry_id):
        with self.conn:
            self.conn.execute("DELETE FROM words WHERE id=?", (entry_id,))

    def duplicate(self, language, word):
        return self.conn.execute("""
            SELECT * FROM words WHERE language_code=? AND normalized_word=?
        """, (LANGUAGES[language], normalize(word))).fetchone()

    def count(self, language):
        return self.conn.execute("SELECT count(*) FROM words WHERE language_code=?",
                                 (LANGUAGES[language],)).fetchone()[0]

    def search(self, language, keyword=""):
        key = normalize(keyword)
        return self.conn.execute("""
            SELECT * FROM words WHERE language_code=?
            AND (instr(normalized_word, ?) OR instr(normalize(meaning_zh), ?))
            ORDER BY updated_at DESC, id DESC
        """, (LANGUAGES[language], key, key)).fetchall()
