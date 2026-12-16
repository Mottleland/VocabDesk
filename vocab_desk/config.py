import json
import os
from pathlib import Path
import re

LANGUAGES = {
    "英语": "en", "西班牙语": "es", "法语": "fr", "德语": "de",
    "日语": "ja", "韩语": "ko", "葡萄牙语": "pt", "意大利语": "it",
    "俄语": "ru", "荷兰语": "nl",
}


def data_dir():
    base = os.getenv("LOCALAPPDATA")
    return Path(base) / "VocabDesk" if base else Path.home() / ".vocabdesk"


def load_config(path):
    defaults = dict(language="英语", geometry="760x720", topmost=True)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaults
    if isinstance(data, dict):
        if isinstance(data.get("language"), str) and data["language"] in LANGUAGES:
            defaults["language"] = data["language"]
        geometry = data.get("geometry")
        if isinstance(geometry, str) and re.fullmatch(
            r"\d{3,5}x\d{3,5}(?:[+-]-?\d{1,6}){2}", geometry
        ):
            defaults["geometry"] = geometry
        if isinstance(data.get("topmost"), bool):
            defaults["topmost"] = data["topmost"]
        if isinstance(data.get("translation"), dict):
            defaults["translation"] = data["translation"]
    return defaults


def save_config(path, **settings):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(settings, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)
