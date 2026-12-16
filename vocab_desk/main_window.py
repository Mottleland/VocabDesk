import queue
import sqlite3
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from . import styles as ui
from .batch import Batch, parse_words
from .config import LANGUAGES
from .translator import translate, TranslationError


def lookup(results, word, code):
    try:
        results.put((translate(word, code), None))
    except TranslationError as exc:
        results.put((None, str(exc)))
    except Exception:
        results.put((None, "查询失败，可手动填写"))


class MainWindow:
    def __init__(self, root, db, config):
        self.root = root
        self.db = db
        self.language = tk.StringVar(value=config["language"])
        self.topmost = tk.BooleanVar(value=config["topmost"])
        self.keyword = tk.StringVar()
        self.word = tk.StringVar()
        self.status = tk.StringVar(value="就绪")
        self.edit_id = None
        self.original_word = None
        self.revision = 0
        self.rows = {}
        self.batch = None
        self.busy = False
        self.guard = None
        ui.setup(root)
        self.build()
        self.word.trace_add("write", self.update_controls)
        self.update_controls()
        self.keyword.trace_add("write", lambda *_: self.refresh())
        self.refresh()
        self.entry.focus_set()

    def pin(self):
        self.root.attributes("-topmost", self.topmost.get())
        self.pin_button.configure(text="✓ 置顶" if self.topmost.get() else "置顶",
                                  style="Accent.TButton" if self.topmost.get() else "TButton")

    def build(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        page = ttk.Frame(self.root, padding=(12, 9), style="Page.TFrame")
        page.grid(sticky="nsew")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)

        def line(parent, row, weight=0, **options):
            frame = ttk.Frame(parent, **options)
            frame.grid(row=row, column=0, sticky="ew")
            frame.columnconfigure(weight, weight=1)
            return frame

        header = line(page, 0, 1, style="Page.TFrame")
        book = tk.Canvas(header, width=26, height=26, bg=ui.BLUE, highlightthickness=0)
        book.grid(row=0, column=0, padx=(0, 7))
        book.create_polygon(4, 6, 11, 7, 12, 9, 12, 21, 10, 19, 4, 18, fill=ui.WHITE)
        book.create_polygon(22, 6, 15, 7, 14, 9, 14, 21, 16, 19, 22, 18, fill=ui.WHITE)
        ttk.Label(header, text="Vocab Desk", style="Brand.TLabel").grid(row=0, column=1, sticky="w")
        self.languages = ttk.Combobox(header, values=list(LANGUAGES), state="readonly",
                                      textvariable=self.language, width=9)
        self.languages.grid(row=0, column=2, padx=6)
        self.languages.bind("<<ComboboxSelected>>", self.switch)
        self.pin_button = ttk.Button(header, command=self.toggle_pin)
        self.pin_button.grid(row=0, column=3)
        self.pin()

        card = line(page, 1, style="Card.TFrame", padding=(12, 9))
        card.grid_configure(pady=9)
        title = line(card, 0)
        self.word_label = ttk.Label(title, text="添加单词", style="Title.TLabel")
        self.word_label.grid(row=0, column=0, sticky="w")
        self.progress = ttk.Label(title, style="Hint.TLabel")
        self.progress.grid(row=0, column=1)
        inputs = line(card, 1)
        inputs.grid_configure(pady=(6, 3))
        self.entry = ttk.Entry(inputs, textvariable=self.word, width=1)
        self.entry.grid(row=0, column=0, sticky="ew")
        self.entry.bind("<Return>", lambda _: self.query_button.invoke())
        self.query_button = ttk.Button(inputs, style="Accent.TButton", command=self.query)
        self.query_button.grid(row=0, column=1, padx=(7, 0))
        self.hint = ttk.Label(card, style="Hint.TLabel", width=1)
        self.hint.grid(row=2, column=0, sticky="ew")
        caption = line(card, 3)
        caption.grid_configure(pady=(6, 4))
        ttk.Label(caption, text="中文释义").grid(row=0, column=0, sticky="w")
        ttk.Label(caption, text="自动释义仅供参考，可自行修改",
                  style="Hint.TLabel").grid(row=0, column=1)
        editor = line(card, 4)
        self.meaning = tk.Text(editor, wrap="char", height=4, width=1, font="TkDefaultFont",
                               relief="flat", borderwidth=0, padx=7, pady=5,
                               background=ui.WHITE, foreground=ui.INK, highlightthickness=1,
                               highlightbackground=ui.LINE, highlightcolor=ui.BLUE)
        self.meaning.grid(row=0, column=0, sticky="ew")
        scroll = ttk.Scrollbar(editor, command=self.meaning.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.meaning.configure(yscrollcommand=scroll.set)

        actions = line(card, 5)
        actions.grid_configure(pady=(8, 0))
        self.save_button = ttk.Button(actions, style="Primary.TButton", command=self.save)
        self.save_button.grid(row=0, column=0, sticky="ew")
        self.secondary = ttk.Button(actions, command=self.clear_or_skip)
        self.secondary.grid(row=0, column=1, padx=(7, 0))
        self.stop = ttk.Button(actions, text="结束批量", command=self.finish_batch)
        self.stop.grid(row=0, column=2, padx=(7, 0))
        self.stop.grid_remove()

        listing = line(page, 2, style="Card.TFrame", padding=(12, 8))
        listing.grid_configure(sticky="nsew")
        listing.rowconfigure(2, weight=1)
        toolbar = line(listing, 0, 2)
        ttk.Label(toolbar, text="我的生词", style="Title.TLabel").grid(row=0, column=0)
        self.count = ttk.Label(toolbar, style="Count.TLabel")
        self.count.grid(row=0, column=1, padx=7)
        self.edit_button = ttk.Button(toolbar, text="编辑", command=self.edit, style="Quiet.TButton")
        self.edit_button.grid(row=0, column=3)
        self.delete_button = ttk.Button(toolbar, text="删除", command=self.delete, style="Delete.TButton")
        self.delete_button.grid(row=0, column=4)
        search = line(listing, 1, 1)
        search.grid_configure(pady=(6, 4))
        ttk.Label(search, text="搜索", style="Hint.TLabel").grid(row=0, column=0, padx=(0, 7))
        ttk.Entry(search, textvariable=self.keyword, width=1).grid(row=0, column=1, sticky="ew")
        ttk.Button(search, text="清除", command=lambda: self.keyword.set(""),
                   style="Quiet.TButton").grid(row=0, column=2, padx=(4, 0))

        self.tree = ttk.Treeview(listing, columns=("word", "meaning"), height=1,
                                 show="", selectmode="browse")
        self.tree.column("word", width=95, minwidth=65)
        self.tree.column("meaning", width=185, minwidth=90)
        self.tree.grid(row=2, column=0, sticky="nsew")
        self.scroll = ttk.Scrollbar(listing, command=self.tree.yview)
        self.scroll.grid(row=2, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=self.scroll.set)
        self.tree.bind("<Double-1>", self.double_click)
        self.empty = ttk.Label(listing, style="Hint.TLabel", anchor="center")
        self.empty.grid(row=2, column=0, sticky="nsew")
        ttk.Label(page, textvariable=self.status, width=1, style="Status.TLabel").grid(
            row=3, column=0, sticky="ew", pady=(6, 0))
        self.root.bind("<Configure>", self.resize, add="+")

    def resize(self, event):
        if event.widget == self.root:
            height = 3 if event.height < 590 else 4
            if self.meaning.cget("height") != height:
                self.meaning.configure(height=height)

    def toggle_pin(self):
        self.topmost.set(not self.topmost.get())
        self.pin()

    def db_error(self, exc):
        messagebox.showerror("数据库操作失败", f"{self.db.path}\n{exc}", parent=self.root)

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        self.rows.clear()
        try:
            self.count.configure(text=str(self.db.count(self.language.get())))
            for row in self.db.search(self.language.get(), self.keyword.get()):
                key = str(row["id"])
                self.rows[key] = row
                summary = " ".join(row["meaning_zh"].split())
                if len(summary) > 60:
                    summary = summary[:60] + "…"
                self.tree.insert("", "end", iid=key, values=(row["word"], summary))
            if self.rows:
                self.empty.grid_remove()
                self.scroll.grid()
            else:
                self.scroll.grid_remove()
                self.empty.configure(text="没有匹配的生词" if self.keyword.get().strip()
                                     else "还没有生词，输入一个单词开始吧。")
                self.empty.grid()
        except sqlite3.Error as exc:
            self.db_error(exc)

    def switch(self, event=None):
        self.clear()
        self.keyword.set("")

    def clear(self):
        self.revision += 1
        self.edit_id = None
        self.original_word = None
        self.busy = False
        self.word.set("")
        self.meaning.delete("1.0", "end")
        self.status.set("就绪")
        self.entry.focus_set()

    def load(self, row):
        self.clear()
        self.edit_id = row["id"]
        self.original_word = row["word"]
        self.word.set(row["word"])
        self.meaning.insert("1.0", row["meaning_zh"])
        self.status.set("正在编辑已有词条")

    def double_click(self, event):
        key = self.tree.identify_row(event.y)
        if not self.batch and key in self.rows:
            self.load(self.rows[key])

    def selected(self):
        if self.batch:
            return None
        selection = self.tree.selection()
        if selection:
            return self.rows[selection[0]]
        self.status.set("请先选择词条")

    def edit(self):
        row = self.selected()
        if row:
            self.load(row)

    def delete(self):
        row = self.selected()
        if not row or not messagebox.askyesno(
            "删除词条", f"确定删除「{row['word'][:50]}」吗？", parent=self.root
        ):
            return
        try:
            self.db.delete(row["id"])
        except sqlite3.Error as exc:
            self.db_error(exc)
            return
        if self.edit_id == row["id"]:
            self.clear()
        self.refresh()
        self.status.set("已删除")

    def fields(self):
        return self.word.get().strip(), self.meaning.get("1.0", "end-1c").strip()

    def input_words(self):
        text = self.word.get().strip()
        # Existing records may predate comma-separated input.
        if self.edit_id and text == self.original_word:
            return [text]
        return parse_words(text)

    def update_controls(self, *_):
        batch = self.batch
        words = self.input_words()
        multiple = len(words) > 1
        existing = batch and batch.current in batch.existing and self.edit_id is None
        if batch:
            self.word_label.configure(text="批量录入")
            self.progress.configure(text=f"{batch.language}   第 {batch.progress} 个")
            hint = "该词已存在，可载入编辑或跳过" if existing else "确认释义后保存，或跳过当前词"
            query = "载入已有词条" if existing else "查询释义"
            self.stop.grid()
        else:
            self.word_label.configure(text="编辑单词" if self.edit_id else "添加单词")
            self.progress.configure(text="")
            hint = f"共识别 {len(words)} 个单词" if multiple else "多个单词可用逗号分隔"
            query = f"批量添加（{len(words)}）" if multiple else "查询释义"
            self.stop.grid_remove()
        self.hint.configure(text=hint)
        self.query_button.configure(text="查询中…" if self.busy else query)
        self.save_button.configure(text="保存并下一个" if batch else
                                   ("保存修改" if self.edit_id else "保存生词"))
        self.secondary.configure(text="跳过" if batch else "清空")
        self.entry.configure(state="readonly" if batch else "normal")
        self.languages.configure(state="disabled" if batch else "readonly")
        for button in (self.edit_button, self.delete_button):
            button.state(["disabled" if batch else "!disabled"])
        self.query_button.state(["disabled" if self.busy else "!disabled"])
        blocked = self.busy or self.guard
        self.secondary.state(["disabled" if batch and blocked else "!disabled"])
        disable_save = (blocked or existing) if batch else multiple
        self.save_button.state(["disabled" if disable_save else "!disabled"])

    def start_batch(self, words):
        try:
            batch = Batch.prepare(self.db, self.language.get(), words)
        except sqlite3.Error as exc:
            self.db_error(exc)
            return
        prompt = (f"即将按顺序处理 {len(batch.words)} 个{batch.language}词条。\n"
                  f"已跳过批内重复 {batch.repeats} 个，待处理中已有 {len(batch.existing)} 个。\n"
                  "每个词都需要单独确认保存。")
        if not messagebox.askokcancel("开始批量添加", prompt, parent=self.root):
            return
        self.batch = batch
        self.show_current()

    def show_current(self):
        batch = self.batch
        self.revision += 1
        self.edit_id = None
        self.meaning.delete("1.0", "end")
        self.word.set(batch.current)
        self.entry.xview_moveto(0)
        if batch.current in batch.existing:
            self.report("已存在，可载入编辑或跳过")
        else:
            self.request()

    def report(self, text):
        prefix = f"批量录入 {self.batch.progress}  ·  " if self.batch else ""
        self.status.set(prefix + text)

    def clear_or_skip(self):
        if not self.batch:
            self.clear()
        elif not self.busy and not self.guard:
            self.advance(False)

    def advance(self, saved):
        self.batch.advance(saved)
        if self.batch.index == len(self.batch.words):
            self.finish_batch(stopped=False)
            return
        # Guard against a second click landing on a fast response or existing word.
        self.guard = self.root.after(350, self.unlock)
        self.show_current()

    def unlock(self):
        self.guard = None
        self.update_controls()

    def finish_batch(self, stopped=True):
        if not self.batch:
            return
        summary = self.batch.summary(stopped)
        if self.guard:
            self.root.after_cancel(self.guard)
            self.guard = None
        self.batch = None
        self.clear()
        self.refresh()
        self.status.set(summary)

    def save(self):
        if self.batch and (self.busy or self.guard):
            return
        words = self.input_words()
        meaning = self.fields()[1]
        if len(words) != 1 or not meaning:
            self.report("请填写单词和中文释义")
            return
        word = words[0]
        language = self.batch.language if self.batch else self.language.get()
        try:
            existing = self.db.duplicate(language, word)
            if existing and existing["id"] != self.edit_id:
                if self.batch:
                    self.batch.existing[word] = existing
                    self.update_controls()
                    self.report("已存在，可载入编辑或跳过")
                elif messagebox.askyesno("重复词条", "该词已存在，是否载入已有词条编辑？",
                                         parent=self.root):
                    self.load(existing)
                return
            if self.edit_id is None:
                self.db.add(language, word, meaning)
            else:
                self.db.update(self.edit_id, word, meaning)
        except sqlite3.Error as exc:
            self.db_error(exc)
            return
        if self.batch:
            self.refresh()
            self.advance(True)
        else:
            self.clear()
            self.refresh()
            self.status.set("已保存")

    def query(self):
        if self.busy:
            return
        if self.batch:
            row = self.batch.existing.get(self.batch.current)
            if row and self.edit_id is None:
                self.edit_id = row["id"]
                self.meaning.delete("1.0", "end")
                self.meaning.insert("1.0", row["meaning_zh"])
                self.update_controls()
                self.report("已载入，保存将更新原词条")
                return
        else:
            words = self.input_words()
            if not words:
                self.status.set("请先输入单词")
                return
            if len(words) > 1:
                self.start_batch(words)
                return
            self.word.set(words[0])
        self.request()

    def request(self):
        fields = self.fields()
        self.busy = True
        self.update_controls()
        self.report("正在查询……")
        results = queue.Queue()
        code = LANGUAGES[self.batch.language if self.batch else self.language.get()]
        threading.Thread(target=lookup, args=(results, fields[0], code), daemon=True).start()
        self.root.after(100, self.poll, results, self.revision, fields)

    def poll(self, results, revision, fields):
        if revision != self.revision:
            return
        try:
            text, error = results.get_nowait()
        except queue.Empty:
            self.root.after(100, self.poll, results, revision, fields)
            return
        self.busy = False
        self.update_controls()
        if self.batch:
            self.batch.query_failed = bool(error)
        if fields != self.fields():
            self.report("输入已更改，已忽略本次查询结果")
        elif error:
            self.report(error)
        else:
            self.meaning.delete("1.0", "end")
            self.meaning.insert("1.0", text)
            self.report("查询完成，请确认后保存")
