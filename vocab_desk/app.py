import sqlite3
import sys

from PySide6.QtWidgets import QApplication

from .config import data_dir, load_config
from .database import Database
from .main_window import MainWindow
from .styles import prompt


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    folder = data_dir()
    path = folder / "vocab.db"
    config_path = folder / "config.json"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        db = Database(path)
    except (OSError, sqlite3.Error) as exc:
        prompt(None, "无法打开数据库", f"{path}\n{exc}", "关闭", cancel=False)
        return

    def handle_error(kind, exc, traceback):
        if issubclass(kind, sqlite3.Error):
            prompt(app.activeWindow(), "数据库操作失败", f"{path}\n{exc}", "知道了", cancel=False)
        else:
            sys.__excepthook__(kind, exc, traceback)

    sys.excepthook = handle_error
    try:
        window = MainWindow(db, load_config(config_path), config_path)
        window.show()
        app.exec()
        # Keep QThread instances alive until outstanding urllib calls return.
        for worker in list(window.detail.workers):
            worker.wait()
    finally:
        db.close()
