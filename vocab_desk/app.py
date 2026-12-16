import sqlite3
import tkinter as tk
from tkinter import messagebox

from .config import data_dir, load_config, save_config
from .database import Database
from .main_window import MainWindow


def main():
    root = tk.Tk()
    root.withdraw()
    root.title("词汇浮窗")
    folder = data_dir()
    path = folder / "vocab.db"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        db = Database(path)
    except (OSError, sqlite3.Error) as exc:
        messagebox.showerror("无法打开数据库", f"{path}\n{exc}", parent=root)
        root.destroy()
        return

    config_path = folder / "config.json"
    config = load_config(config_path)
    root.minsize(380, 520)
    root.resizable(True, True)
    root.geometry(config["geometry"])
    window = MainWindow(root, db, config)

    def close():
        try:
            save_config(config_path, geometry=root.geometry(),
                        language=window.language.get(), topmost=window.topmost.get())
        except OSError as exc:
            messagebox.showerror("无法保存窗口设置", f"{config_path}\n{exc}", parent=root)
        db.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    root.deiconify()
    root.mainloop()
