from html import escape
import re

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QSize
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QFrame, QHeaderView, QLineEdit,
    QSizePolicy, QTextEdit, QTreeWidget, QTreeWidgetItem, QWidget)

from . import styles as ui
from .batch import Batch, parse_words
from .styles import button, label, layout, SurfaceCard
from .translator import TranslationError
from .translation import TranslationService


def word_tooltip(word, meaning):
    def wrap(value):
        # Qt rich text needs break opportunities inside long, unspaced strings.
        plain = re.sub(r"(\S{32})(?=\S)", r"\1" + "\u200b", value)
        return escape(plain).replace("\n", "<br>")
    return f"<div><b>{wrap(word)}</b><br>{wrap(meaning)}</div>"


class Lookup(QThread):
    result = Signal(int, tuple, object, str, bool)

    def __init__(self, generation, fields, code, service, words=None):
        super().__init__()
        self.service = service
        self.words = words
        self.generation, self.fields, self.code = generation, fields, code

    def run(self):
        text = error = ""
        try:
            if self.words:
                text = self.service.translate_batch(self.words, self.code)
            else:
                text = self.service.translate(self.fields[0], self.code)
        except TranslationError as exc:
            error = str(exc)
        except Exception:
            error = "查询失败，可手动填写"
        self.result.emit(self.generation, self.fields, text, error, bool(self.words))


class RowEditor(QFrame):
    def __init__(self, row, page):
        super().__init__()
        self.setObjectName("inline")
        self.row = row
        box = layout(self, margin=8, gap=6)
        inputs = layout(horizontal=True, gap=6)
        self.word = QLineEdit(row["word"])
        self.word.setPlaceholderText("单词")
        self.query = button("查询释义", page.query_inline, "soft")
        inputs.addWidget(self.word, 1)
        inputs.addWidget(self.query)
        box.addLayout(inputs)
        self.meaning = QTextEdit()
        self.meaning.setAcceptRichText(False)
        self.meaning.setPlainText(row["meaning_zh"])
        self.meaning.setFixedHeight(72)
        self.meaning.setTabChangesFocus(True)
        box.addWidget(self.meaning)
        actions = layout(horizontal=True)
        self.engine = label(page.service.name, "muted")
        actions.addWidget(self.engine)
        actions.addStretch()
        self.cancel = button("取消", page.close_inline, "quiet")
        self.save = button("保存修改", page.save_inline, "primary")
        actions.addWidget(self.cancel)
        actions.addWidget(self.save)
        box.addLayout(actions)

    def fields(self):
        return self.word.text().strip(), self.meaning.toPlainText().strip()


class NotebookPage(QWidget):
    def __init__(self, db, start_review, service):
        super().__init__()
        self.setObjectName("page")
        self.db = db
        self.service = service
        self.book = self.batch = self.editing = None
        self.inline = None
        self.generation = 0
        self.busy = False
        self.workers = set()
        self.guard = QTimer(self)
        self.guard.setSingleShot(True)
        self.guard.timeout.connect(self.controls)
        box = layout(self, gap=10)
        self.editor = SurfaceCard(gap=8)
        self.editor.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.editor.setObjectName("folded")
        self.editor.graphicsEffect().setEnabled(False)
        box.addWidget(self.editor)
        heading = layout(horizontal=True)
        self.caption = button("添加单词", role="fold")
        self.caption.setCheckable(True)
        self.caption.toggled.connect(self.expand)
        self.progress = label("", "muted")
        self.arrow = button("", self.caption.toggle, "quiet", "down")
        self.arrow.setAccessibleName("展开或收起添加单词")
        heading.addWidget(self.caption, 1)
        self.engine = label(service.name, "muted")
        self.engine.hide()
        heading.addWidget(self.engine)
        heading.addWidget(self.progress)
        heading.addWidget(self.arrow)
        self.editor.box.addLayout(heading)
        self.form = QWidget()
        self.form.setObjectName("page")
        self.editor.box.addWidget(self.form)
        form = layout(self.form, gap=8)
        self.form.hide()
        inputs = layout(horizontal=True)
        self.word = QLineEdit(placeholderText="输入单词，多个单词用逗号分隔")
        self.query_button = button("查询释义", self.query, "soft", "search")
        self.word.returnPressed.connect(self.query_button.click)
        inputs.addWidget(self.word, 1)
        inputs.addWidget(self.query_button)
        form.addLayout(inputs)
        self.meaning = QTextEdit(placeholderText="中文释义   ·   可手动填写或修改自动译文")
        self.meaning.setAcceptRichText(False)
        self.meaning.setTabChangesFocus(True)
        form.addWidget(self.meaning)
        actions = layout(horizontal=True)
        self.save_button = button("保存生词", self.save, "primary")
        self.secondary = button("清空", self.clear_or_skip, "quiet")
        self.stop = button("结束批量", self.finish_batch, "danger")
        actions.addWidget(self.save_button, 1)
        actions.addWidget(self.secondary)
        actions.addWidget(self.stop)
        form.addLayout(actions)
        self.listing = SurfaceCard(gap=8)
        box.addWidget(self.listing, 1)
        listing = self.listing.box
        header = layout(horizontal=True, gap=6)
        header.addWidget(label("我的生词", "title"))
        self.count = label("0", "badge")
        header.addWidget(self.count)
        header.addStretch()
        self.edit_button = button("编辑", self.edit, "quiet")
        self.delete_button = button("删除", self.delete, "danger")
        self.review = button("启动复习", start_review, "soft", "review")
        for btn in (self.edit_button, self.delete_button, self.review):
            header.addWidget(btn)
        listing.addLayout(header)
        filters = layout(horizontal=True)
        self.search = QLineEdit(placeholderText="搜索单词或释义")
        self.search.addAction(ui.icon("search", ui.MUTED), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.sort = ui.Selector()
        self.sort.setObjectName("sort")
        self.sort.addItems(["最近添加", "最早添加"])
        self.sort.setMinimumWidth(118)
        filters.addWidget(self.search, 1)
        filters.addWidget(self.sort)
        listing.addLayout(filters)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(False)
        self.tree.setVerticalScrollMode(QTreeWidget.ScrollPerPixel)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tree.setMinimumHeight(40)
        self.tree.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Fixed)
        self.tree.itemDoubleClicked.connect(self.edit)
        self.tree.itemSelectionChanged.connect(self.selection)
        listing.addWidget(self.tree, 1)
        self.empty = label("", "muted", True)
        listing.addWidget(self.empty, 1)
        self.status = label("", "muted")
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status.setMinimumHeight(20)
        status_line = layout(horizontal=True, gap=4)
        status_line.addWidget(self.status, 1)
        self.once = button("本次用 MyMemory", self.use_memory, "quiet")
        self.once.hide()
        status_line.addWidget(self.once)
        box.addLayout(status_line)
        self.search.textChanged.connect(self.refresh)
        self.sort.currentIndexChanged.connect(self.refresh)
        self.word.textChanged.connect(self.controls)
        self.compact(False)

    def expand(self, expanded):
        self.engine.setVisible(expanded)
        self.form.setVisible(expanded)
        self.progress.setVisible(expanded)
        self.editor.setObjectName("card" if expanded else "folded")
        self.editor.style().unpolish(self.editor)
        self.editor.style().polish(self.editor)
        self.editor.graphicsEffect().setEnabled(expanded and not self.window().property("textOnly"))
        self.update_editor_spacing()
        self.caption.setText("批量录入" if expanded and self.batch else "添加单词")
        self.arrow.setIcon(ui.icon("up" if expanded else "down"))
        if expanded:
            self.word.setFocus()

    def update_editor_spacing(self):
        if self.caption.isChecked():
            self.editor.box.setContentsMargins(self.listing.box.contentsMargins())
        else:
            self.editor.box.setContentsMargins(12, 3, 6, 3)

    def compact(self, small, compact=False):
        self.layout().setSpacing(4 if compact else 10)
        self.review.setText("复习" if compact else "启动复习")
        self.meaning.setFixedHeight(64 if small else 86)
        m = 8 if compact else 12 if small else 16
        self.listing.box.setContentsMargins(m, m, m, m)
        self.update_editor_spacing()
        self.listing.box.setSpacing(6 if small else 9)
        self.editor.box.setSpacing(6 if small else 9)

    def resizeEvent(self, event):
        self.tree.setColumnWidth(0, int(self.width() * .36))
        super().resizeEvent(event)

    def open_book(self, book):
        self.caption.setChecked(False)
        self.book = book
        self.language = book["language_name"]
        self.book_id = book["id"]
        self.search.clear()
        self.sort.setCurrentIndex(0)
        self.refresh()
        self.clear()

    def reset(self):
        self.inline = None
        self.caption.setChecked(False)
        self.book = self.batch = None
        self.guard.stop()
        self.clear()

    def cancel_query(self):
        self.generation += 1
        self.once.hide()
        self.busy = False
        self.controls()

    def clear(self):
        self.editing = None
        self.cancel_query()
        self.word.clear()
        self.meaning.clear()
        self.report("")
        self.word.setFocus()

    def refresh(self):
        if not self.book:
            return
        rows = self.db.search(self.language, self.search.text(), self.book_id, self.sort.currentIndex() == 1)
        total = self.db.count(self.language, self.book_id)
        self.count.setText(str(total))
        self.tree.clear()
        for row in rows:
            summary = " ".join(row["meaning_zh"].split())
            item = QTreeWidgetItem([row["word"], summary[:110] + ("…" if len(summary)>110 else "")])
            item.setData(0, Qt.UserRole, dict(row))
            tooltip = word_tooltip(row["word"], row["meaning_zh"])
            item.setToolTip(0, tooltip)
            item.setToolTip(1, tooltip)
            item.setSizeHint(0, QSize(0, 39))
            item.setForeground(1, QColor(ui.MUTED))
            font = self.tree.font()
            font.setWeight(font.Weight.DemiBold)
            item.setFont(0, font)
            self.tree.addTopLevelItem(item)
        self.tree.setVisible(bool(rows))
        self.empty.setVisible(not rows)
        self.empty.setText("没有匹配的生词" if total else "还没有生词，输入一个单词开始吧。")
        self.controls()

    def selection(self):
        enabled = not self.inline and not self.batch and bool(self.tree.selectedItems())
        self.edit_button.setEnabled(enabled)
        self.delete_button.setEnabled(enabled)

    def edit(self):
        if self.inline or self.batch or not self.tree.selectedItems():
            return
        item = self.tree.selectedItems()[0]
        self.cancel_query()
        self.caption.setChecked(False)
        self.inline = RowEditor(item.data(0, Qt.UserRole), self)
        item.setFirstColumnSpanned(True)
        item.setText(0, "")
        self.tree.setItemWidget(item, 0, self.inline)
        self.inline.ensurePolished()
        item.setSizeHint(0, QSize(0, self.inline.sizeHint().height() + 10))
        self.tree.scrollToItem(item, QTreeWidget.PositionAtCenter)
        self.inline.word.setFocus()
        self.controls()
        self.report("")

    def query_inline(self):
        if not self.inline or self.busy:
            return
        word, _ = self.inline.fields()
        if not word or len(parse_words(word)) != 1:
            self.report("请输入一个单词或短语")
            return
        self.request()

    def save_inline(self):
        if not self.inline:
            return
        word, meaning = self.inline.fields()
        if not word or not meaning:
            self.report("请填写单词和中文释义")
            return
        row = self.inline.row
        existing = self.db.duplicate(self.language, word)
        if existing and existing["id"] != row["id"]:
            self.report(f"该词已存在于《{existing['book_name']}》")
            return
        self.db.update(row["id"], word, meaning, self.book_id)
        self.close_inline()
        self.report("已保存修改")

    def close_inline(self):
        if not self.inline:
            return
        key = self.inline.row["id"]
        self.inline = None
        self.cancel_query()
        self.refresh()
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            if item.data(0, Qt.UserRole)["id"] == key:
                self.tree.setCurrentItem(item)
                self.tree.scrollToItem(item)
                break
        self.report("")

    def load(self, row):
        if not self.batch:
            self.search.clear()
            for index in range(self.tree.topLevelItemCount()):
                item = self.tree.topLevelItem(index)
                if item.data(0, Qt.UserRole)["id"] == row["id"]:
                    self.tree.setCurrentItem(item)
                    self.edit()
                    break
            return
        self.clear()
        self.editing = row
        self.word.setText(row["word"])
        self.meaning.setPlainText(row["meaning_zh"])
        self.controls()
        self.report("已载入词条，保存将更新原释义")

    def delete(self):
        if self.batch or not self.tree.selectedItems():
            return
        row = self.tree.selectedItems()[0].data(0, Qt.UserRole)
        if ui.prompt(self, "删除词条", f"确定删除「{row['word'][:48]}」？", "删除", danger=True):
            self.db.delete(row["id"], self.book_id)
            if self.editing and self.editing["id"] == row["id"]:
                self.clear()
            self.refresh()
            self.report("已删除")

    def fields(self):
        if self.inline:
            return self.inline.fields()
        return self.word.text().strip(), self.meaning.toPlainText().strip()

    def input_words(self):
        value = self.word.text().strip()
        if self.editing and self.editing["word"] == value:
            return [value]
        return parse_words(value)

    def controls(self):
        self.engine.setText(self.service.name)
        if self.inline:
            self.inline.engine.setText(self.service.name)
        for widget in (self.caption, self.arrow, self.search, self.sort):
            widget.setEnabled(self.inline is None)
        if self.inline:
            self.inline.query.setEnabled(not self.busy)
            self.inline.query.setText("查询中…" if self.busy else "查询释义")
        batch = self.batch
        words = self.input_words()
        multiple = len(words) > 1
        existing = batch.existing.get(batch.current) if batch and not self.editing else None
        self.caption.setText("批量录入" if batch and self.caption.isChecked() else "添加单词")
        self.progress.setVisible(self.caption.isChecked())
        self.progress.setText(batch.progress if batch else f"{len(words)} 个词" if multiple else "")
        query = f"批量添加（{len(words)}）" if multiple else "查询释义"
        if existing:
            query = "载入已有词条" if existing["notebook_id"] == self.book_id else "其他单词本已有"
        self.query_button.setText("查询中…" if self.busy else query)
        self.query_button.setEnabled(not self.busy and not (existing and existing["notebook_id"] != self.book_id))
        self.save_button.setText("保存并下一个" if batch else "保存修改" if self.editing else "保存生词")
        self.secondary.setText("跳过" if batch else "清空")
        self.stop.setVisible(bool(batch))
        self.word.setReadOnly(bool(batch))
        self.meaning.setReadOnly(bool(existing))
        blocked = self.busy or self.guard.isActive()
        self.secondary.setEnabled(not (batch and blocked))
        self.save_button.setEnabled(not (multiple or existing or (batch and blocked)))
        self.review.setEnabled(not self.inline and not batch and self.count.text() != "0")
        self.selection()

    def start_batch(self, words):
        batch = Batch.prepare(self.db, self.language, words)
        prompt = (f"按顺序处理 {len(batch.words)} 个{batch.language}词条，每个词单独确认保存。\n"
                  f"跳过批内重复 {batch.repeats} 个，词库中已有 {len(batch.existing)} 个。")
        count = len(batch.pending_words)
        if self.service.engine == "llm" and count:
            prompt += (f"\n将一次性向 {self.service.name} 发送 {count} 个新词，"
                       f"本次输出上限为 {self.service.token_limit(count)} Token。")
        if ui.prompt(self, "批量添加", prompt, "开始添加"):
            self.batch = batch
            self.show_current()

    def show_current(self):
        batch = self.batch
        self.clear()
        self.word.setText(batch.current)
        self.word.setCursorPosition(0)
        existing = batch.existing.get(batch.current)
        if existing:
            self.report(f"该词已存在于《{existing['book_name']}》")
        elif batch.translations is not None:
            self.use_batch_result()
        elif self.service.engine == "llm":
            batch.translations = {}
            self.request(words=batch.pending_words)
        else:
            self.request()

    def use_batch_result(self):
        batch = self.batch
        text = batch.translations.get(batch.current)
        batch.query_failed = not text
        if text:
            self.meaning.setPlainText(text)
            self.report("已填入批量释义，请确认后保存")
        else:
            error = batch.translation_error or "该词未匹配到释义，可单独查询或手动填写"
            self.report(error)
            self.once.setVisible(self.service.engine == "llm")
            if not batch.manual and self.service.engine == "llm":
                self.offer_retry(error, self.service, batch.pending_words)
            else:
                self.meaning.setFocus()

    def offer_retry(self, error, service, words=None):
        if words:
            detail = (f"当前进度 {self.batch.progress}，整批词条已保留。"
                      f"重试将向 {service.name} 一次请求剩余 {len(words)} 个未翻译的新词。")
        else:
            detail = f"已保留当前输入。重试将再次用 {service.name} 查询当前词。"
        if ui.prompt(self, "翻译失败", f"{error}\n\n{detail}", "重试", cancel_text="手工录入"):
            self.request(service=service, words=words)
            return
        if words:
            self.batch.manual = True
        if not self.inline:
            self.caption.setChecked(True)
        field = self.inline.meaning if self.inline else self.meaning
        field.setFocus()
        self.report("请手工填写释义后保存")

    def report(self, text):
        prefix = f"批量录入 {self.batch.progress}  ·  " if self.batch else ""
        self.status.setText(prefix + text)
        self.status.setToolTip(prefix + text)

    def clear_or_skip(self):
        if not self.batch:
            self.clear()
        elif not self.busy and not self.guard.isActive():
            self.advance(False)

    def advance(self, saved):
        self.batch.advance(saved)
        if self.batch.index == len(self.batch.words):
            self.finish_batch(stopped=False)
        else:
            self.guard.start(350)
            self.show_current()

    def finish_batch(self, *, stopped=True):
        if not self.batch:
            return
        summary = self.batch.summary(stopped)
        self.guard.stop()
        self.batch = None
        self.clear()
        self.refresh()
        self.report(summary)

    def save(self):
        if not self.book or (self.batch and (self.busy or self.guard.isActive())):
            return
        words = self.input_words()
        meaning = self.fields()[1]
        if len(words) != 1 or not meaning:
            self.report("请填写单词和中文释义")
            return
        word = words[0]
        existing = self.db.duplicate(self.language, word)
        if existing and (not self.editing or existing["id"] != self.editing["id"]):
            message = f"该词已存在于《{existing['book_name']}》"
            self.report(message)
            if existing["notebook_id"] == self.book_id and ui.prompt(
                    self, "重复词条", message + "，是否载入编辑？", "载入编辑"):
                self.load(existing)
            return
        if self.editing:
            self.db.update(self.editing["id"], word, meaning, self.book_id)
        else:
            self.db.add(self.language, word, meaning, self.book_id)
        self.refresh()
        if self.batch:
            self.advance(True)
        else:
            self.clear()
            self.report("已保存")

    def query(self):
        if not self.book or self.busy:
            return
        if self.batch:
            row = self.batch.existing.get(self.batch.current)
            if row and not self.editing:
                if row["notebook_id"] == self.book_id:
                    self.load(row)
                return
        else:
            words = self.input_words()
            if not words:
                self.report("请先输入单词")
                return
            if len(words) > 1:
                self.start_batch(words)
                return
            self.word.setText(words[0])
        self.request()

    def use_memory(self):
        if not self.busy and len(parse_words(self.fields()[0])) == 1:
            self.request(TranslationService())

    def request(self, service=None, words=None):
        self.once.hide()
        self.generation += 1
        self.busy = True
        self.controls()
        self.report(f"正在一次查询 {len(words)} 个新词……" if words else "正在查询……")
        self.request_service = service or self.service
        worker = Lookup(self.generation, self.fields(), self.book["language_code"], self.request_service, words)
        self.workers.add(worker)
        worker.result.connect(self.receive, Qt.QueuedConnection)
        worker.finished.connect(self.cleanup, Qt.QueuedConnection)
        worker.start()

    def cleanup(self):
        worker = self.sender()
        self.workers.discard(worker)
        worker.deleteLater()

    def receive(self, generation, fields, text, error, bulk):
        if generation != self.generation:
            return
        self.busy = False
        self.controls()
        if self.batch and bulk:
            if isinstance(text, dict):
                self.batch.translations.update(text)
            self.batch.translation_error = error
            if fields != self.fields():
                self.report("已保留手动输入，其余词按顺序展示")
            else:
                self.use_batch_result()
            return
        if self.batch:
            self.batch.query_failed = bool(error)
        if fields != self.fields():
            self.report("输入已更改，已忽略本次查询结果")
        elif error:
            self.report(error)
            self.once.setVisible(self.service.engine == "llm")
            self.offer_retry(error, self.request_service)
        else:
            field = self.inline.meaning if self.inline else self.meaning
            if fields[1] and not ui.prompt(self, "已有释义", f"用查询结果替换当前内容？\n{text[:120]}", "替换"):
                self.report("已保留原释义")
                return
            field.setPlainText(text)
            self.report("查询完成，请确认后保存")
