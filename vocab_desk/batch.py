from dataclasses import dataclass

from .database import normalize


def parse_words(text):
    parts = text.replace("，", ",").split(",")
    return [part.strip() for part in parts if part.strip()]


@dataclass
class Batch:
    language: str
    words: list[str]
    existing: dict
    repeats: int
    index: int = 0
    saved: int = 0
    skipped: int = 0
    failed: int = 0
    query_failed: bool = False
    translations: dict[str, str] | None = None
    translation_error: str = ""
    manual: bool = False

    @property
    def pending_words(self):
        translated = self.translations or {}
        return tuple(word for word in self.words[self.index:]
                     if word not in self.existing and word not in translated)

    @classmethod
    def prepare(cls, db, language, words):
        unique = {}
        for word in words:
            unique.setdefault(normalize(word), word)
        existing = {}
        for word in unique.values():
            row = db.duplicate(language, word)
            if row:
                existing[word] = row
        return cls(language, list(unique.values()), existing, len(words) - len(unique))

    @property
    def current(self):
        return self.words[self.index]

    @property
    def progress(self):
        return f"{self.index + 1}/{len(self.words)}"

    def advance(self, saved):
        if saved:
            self.saved += 1
        else:
            self.skipped += 1
            if self.query_failed:
                self.failed += 1
        self.query_failed = False
        self.index += 1

    def summary(self, stopped):
        title = "已结束批量录入" if stopped else "批量录入完成"
        failures = self.failed + int(stopped and self.query_failed)
        return (f"{title}  ·  保存 {self.saved}  跳过 {self.skipped}  "
                f"重复 {self.repeats + len(self.existing)}  失败 {failures}")
