from datetime import date, datetime
import re
import sqlite3

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (QApplication, QButtonGroup, QGridLayout, QSpinBox,
    QMainWindow, QMenu, QScrollArea, QSizePolicy, QStackedWidget,
    QTextEdit, QWidget)

from . import styles as ui
from .config import LANGUAGES, save_config
from .notebook_page import NotebookPage
from .settings import SettingsDialog
from .translation import TranslationService, TranslationError
from .styles import button, icon, label, layout, SurfaceCard


class NotebookCard(SurfaceCard):
    opened = Signal()

    def __init__(self, book, index, owner):
        super().__init__("book", 17, 7)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(book["name"])
        self.setMinimumHeight(172)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.opened.connect(lambda: owner.open_book(book))
        color, bg = ui.ACCENTS[index % len(ui.ACCENTS)]
        top = layout(horizontal=True)
        badge = label(center=True)
        badge.setFixedSize(38, 38)
        badge.setStyleSheet(f"background:{bg}; border-radius:11px")
        badge.setPixmap(icon("book" if book["is_default"] else "notebook", color, 24).pixmap(QSize(24, 24), self.devicePixelRatioF()))
        top.addWidget(badge)
        top.addStretch()
        if not book["is_default"]:
            more = button("", role="quiet", symbol="more")
            more.setToolTip("单词本选项")
            menu = QMenu(more)
            menu.addAction("重命名", lambda: owner.name_book(book))
            menu.addAction("删除单词本", lambda: owner.remove_book(book))
            more.clicked.connect(lambda: menu.popup(more.mapToGlobal(more.rect().bottomLeft())))
            top.addWidget(more)
        self.box.addLayout(top)
        self.name = book["name"]
        self.title = label("", "title")
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.title.setToolTip(self.name)
        self.box.addWidget(self.title)
        self.box.addWidget(label(f"{book['language_name']} · {book['total']} 词", "muted"))
        self.box.addStretch()
        stamp = datetime.fromisoformat(book["updated_at"])
        days = (date.today() - stamp.date()).days
        when = ["今天", "昨天"][days] if days in (0, 1) else stamp.strftime("%Y-%m-%d")
        bottom = layout(horizontal=True, gap=5)
        bottom.addWidget(label(f"最近更新  {when}", "muted"))
        bottom.addStretch()
        arrow = label()
        arrow.setPixmap(icon("next").pixmap(QSize(18, 18), self.devicePixelRatioF()))
        bottom.addWidget(arrow)
        self.box.addLayout(bottom)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.title.setText(self.title.fontMetrics().elidedText(self.name, Qt.ElideRight, self.width()-36))

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.opened.emit()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Space):
            self.opened.emit()
        else:
            super().keyPressEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, db, config, config_path=None):
        super().__init__()
        self.db = db
        self.config_path = config_path
        self.setWindowTitle("Vocab Desk")
        self.setWindowIcon(icon("book", size=32))
        self.setMinimumSize(350, 500)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(ui.QSS)
        root = ui.Background()
        self.setCentralWidget(root)
        self.outer = layout(root, margin=22, gap=14)
        header = layout(horizontal=True, gap=6)
        self.outer.addLayout(header)
        self.brand = label("Vocab Desk", "brand")
        self.logo = label()
        self.logo.setObjectName("logo")
        self.logo.setPixmap(icon("book", size=30).pixmap(QSize(30, 30), self.devicePixelRatioF()))
        self.back = button("我的单词本", self.go_back, symbol="back")
        self.title = label("", "title", True)
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.language = ui.Selector()
        self.language.addItems(list(LANGUAGES))
        self.language.setCurrentText(config["language"])
        self.language.setMinimumWidth(115)
        self.lang_tag = label("", "badge")
        self.pin = button("置顶", self.toggle_pin, symbol="pin")
        self.pin.setCheckable(True)
        self.settings = button("", self.open_settings, "quiet", "gear")
        self.settings.setToolTip("全局设置")
        self.settings.setAccessibleName("全局设置")
        self.settings.setFixedWidth(32)
        self.transparent = button("透明", self.toggle_transparency)
        self.transparent.setCheckable(True)
        self.transparent.setToolTip("只显示文字，按 Esc 恢复窗口")
        self.escape = QShortcut(QKeySequence("Esc"), self)
        self.escape.activated.connect(self.restore_background)
        self.pin.setChecked(config["topmost"])
        self.setWindowFlag(Qt.WindowStaysOnTopHint, self.pin.isChecked())
        for widget in (self.logo, self.brand, self.back, self.title, self.language, self.lang_tag,
                       self.transparent, self.pin, self.settings):
            header.addWidget(widget, int(widget is self.title))
        self.stack = QStackedWidget()
        self.outer.addWidget(self.stack, 1)
        self.dashboard = QWidget()
        self.dashboard.setObjectName("page")
        home = layout(self.dashboard, gap=7)
        home.setContentsMargins(0, 10, 0, 0)
        home.addWidget(label("我的单词本", "heading"))
        self.tip = label("", "muted")
        home.addWidget(self.tip)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        home.addWidget(self.area, 1)
        self.detail = NotebookPage(db, self.start_review, TranslationService(config.get("translation")))
        self.review = ReviewPage(db, self.go_back)
        for page in (self.dashboard, self.detail, self.review):
            self.stack.addWidget(page)
        self.language.currentTextChanged.connect(self.home)
        self.home()
        self.restore_geometry(config["geometry"])

    def restore_geometry(self, geometry):
        match = re.fullmatch(r"(\d+)x(\d+)(?:([+-]-?\d+)([+-]-?\d+))?", geometry)
        if not match:
            return
        w, h, x, y = match.groups()
        self.resize(int(w), int(h))
        if x:
            self.move(int(x.lstrip("+")), int(y.lstrip("+")))
            if not any(s.availableGeometry().contains(self.frameGeometry().center())
                       for s in QApplication.screens()):
                self.move(QApplication.primaryScreen().availableGeometry().center() - self.rect().center())

    def toggle_pin(self, checked):
        position = self.pos()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, checked)
        self.show()
        self.move(position)

    def restore_background(self):
        if self.transparent.isChecked():
            self.transparent.click()

    def toggle_transparency(self, enabled):
        geometry = self.geometry()
        self.transparent.setText("恢复" if enabled else "透明")
        self.setWindowFlag(Qt.FramelessWindowHint, enabled)
        self.setWindowFlag(Qt.NoDropShadowWindowHint, enabled)
        self.centralWidget().text_only = enabled
        self.setProperty("textOnly", enabled)
        self.setStyleSheet(ui.TEXT_ONLY if enabled else ui.QSS)
        self.settings.setVisible(not enabled)
        self.detail.arrow.setVisible(not enabled)
        self.detail.search.setClearButtonEnabled(not enabled)
        for action in self.detail.search.actions():
            action.setVisible(not enabled)
        self.update_title()
        ui.style_text_mode(self.centralWidget(), enabled)
        self.setGeometry(geometry)
        self.show()
        self.activateWindow()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "stack"):
            return
        compact = self.height() < 580 or self.width() < 450
        margin = 9 if compact else 14 if self.height() < 640 or self.width() < 615 else 22
        self.outer.setSpacing(6 if compact else 14)
        self.outer.setContentsMargins(margin, margin, margin, margin)
        self.detail.compact(self.height() < 640 or self.width() < 500, compact)
        m = 12 if compact else 30
        self.review.box.setContentsMargins(m, m, m, m)
        self.review.box.setSpacing(5 if compact else 16)
        self.update_title()

    def update_title(self):
        narrow = self.width() < 590
        tiny = self.width() < 450
        text_only = self.transparent.isChecked()
        self.pin.setText("" if tiny and not text_only else "置顶")
        self.pin.setToolTip("置顶")
        self.pin.setFixedWidth(34 if tiny else 78)
        self.brand.setText("Vocab" if tiny else "Vocab Desk")
        self.language.setFixedWidth(118)
        self.lang_tag.setVisible(not tiny and self.stack.currentWidget() is not self.dashboard)
        self.transparent.setFixedWidth(56)
        self.logo.setVisible(not self.transparent.isChecked() and not narrow and self.stack.currentWidget() is self.dashboard)
        back = "退出复习" if self.stack.currentWidget() is self.review else "我的单词本"
        self.back.setText("返回" if narrow and back == "我的单词本" else back)
        if tiny:
            self.back.setText("返回")
        self.back.setToolTip(back)
        self.title.setText(self.title.fontMetrics().elidedText(
            self.title.toolTip(), Qt.ElideRight, max(65, self.width() - (260 if tiny else 380))))

    def page(self, target):
        home = target is self.dashboard
        for widget in (self.language, self.logo, self.brand):
            widget.setVisible(home)
        self.back.setVisible(not home)
        self.lang_tag.setVisible(not home)
        self.lang_tag.setText(self.language.currentText())
        self.title.setToolTip("" if home else self.detail.book["name"])
        self.stack.setCurrentWidget(target)
        self.update_title()

    def home(self):
        self.detail.reset()
        self.page(self.dashboard)
        books = self.db.books(self.language.currentText())
        empty = len(books) == 1 and not books[0]["total"]
        self.tip.setText("进入单词本，开始添加生词" if empty else "选择一个单词本开始管理和复习")
        body = QWidget()
        body.setObjectName("page")
        grid = QGridLayout(body)
        grid.setContentsMargins(4, 12, 6, 12)
        grid.setSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(len(books)//2 + 1, 1)
        for i, book in enumerate(books):
            grid.addWidget(NotebookCard(book, i, self), i // 2, i % 2)
        new = button(" 新建单词本", lambda: self.name_book(), "new", "plus")
        new.setMinimumHeight(172)
        new.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        grid.addWidget(new, len(books)//2, len(books)%2)
        self.area.setWidget(body)
        if self.transparent.isChecked():
            ui.style_text_mode(body, True)

    def name_book(self, book=None):
        name = ui.prompt(self, "重命名单词本" if book else "新建单词本",
                         "单词本名称", "保存" if book else "创建", initial=book["name"] if book else "")
        if name is False:
            return
        try:
            if book:
                self.db.rename_book(book["id"], name)
            else:
                self.db.create_book(self.language.currentText(), name)
        except (ValueError, sqlite3.IntegrityError) as exc:
            ui.prompt(self, "无法保存单词本", str(exc), "知道了", cancel=False)
            return
        self.home()

    def remove_book(self, book):
        if ui.prompt(self, "删除单词本",
                f"确定删除《{book['name'][:50]}》？其中的单词和复习记录将移至同语言的默认单词本。",
                "删除单词本", danger=True):
            self.db.delete_book(book["id"])
            self.home()

    def open_book(self, book):
        self.detail.open_book(book)
        self.page(self.detail)
        self.detail.tree.setFocus()

    def go_back(self):
        if self.stack.currentWidget() is self.review:
            self.review.reset()
            self.page(self.detail)
            self.detail.refresh()
        else:
            self.home()

    def start_review(self):
        book = self.detail.book
        total = self.db.count(book["language_name"], book["id"])
        if not total:
            self.detail.refresh()
            self.detail.report("请先添加单词")
            return
        dialog = ReviewDialog(self, book, total)
        dialog.accepted.connect(lambda: self.begin_round(book["id"], dialog.round_size()))
        dialog.finished.connect(dialog.deleteLater)
        dialog.open()

    def begin_round(self, book_id, count):
        if not self.review.start(book_id, count):
            self.detail.refresh()
            self.detail.report("请先添加单词")
            return
        self.detail.cancel_query()
        self.detail.report("")
        self.page(self.review)

    def open_settings(self):
        dialog = SettingsDialog(self)
        dialog.finished.connect(dialog.deleteLater)
        dialog.open()

    def persist(self, service):
        if self.config_path:
            r = self.normalGeometry() if self.isMaximized() else self.geometry()
            pos = self.frameGeometry().topLeft() if not self.isMaximized() else r.topLeft()
            save_config(self.config_path, geometry=f"{r.width()}x{r.height()}{pos.x():+d}{pos.y():+d}",
                        language=self.language.currentText(), topmost=self.pin.isChecked(),
                        translation=service.public_config())

    def apply_translation(self, service):
        self.persist(service)
        self.detail.service = service
        self.detail.cancel_query()
        self.detail.report("翻译设置已保存")

    def closeEvent(self, event):
        try:
            self.persist(self.detail.service)
        except (OSError, TranslationError) as exc:
            ui.prompt(self, "设置保存失败", str(exc), "知道了", cancel=False)
        self.detail.cancel_query()
        super().closeEvent(event)


class ReviewDialog(ui.Dialog):
    def __init__(self, parent, book, total):
        super().__init__(parent, "开始复习")
        self.total = total
        box = self.box
        name = f"{book['language_name']} · {book['name']}"
        title = label("", "title")
        title.setText(title.fontMetrics().elidedText(name, Qt.ElideRight, 310))
        title.setToolTip(name)
        box.addWidget(title)
        box.addWidget(label(f"共有 {total} 个单词", "muted"))
        box.addWidget(label("选择本轮数量"))
        options = layout(horizontal=True, gap=5)
        box.addLayout(options)
        self.group = QButtonGroup(self)
        self.presets = {}
        for text in ("10", "20", "50", "全部", "自定义"):
            btn = button(text, role="quantity")
            btn.setAutoDefault(False)
            btn.setCheckable(True)
            self.group.addButton(btn)
            options.addWidget(btn, 1)
            self.presets[text] = btn
        self.custom = QWidget()
        self.custom.setObjectName("page")
        custom = layout(self.custom, horizontal=True)
        custom.addWidget(label(f"自定义（1–{total}）"))
        custom.addStretch()
        self.count = QSpinBox()
        self.count.setRange(1, total)
        self.count.setValue(min(20, total))
        self.count.setButtonSymbols(QSpinBox.NoButtons)
        self.count.setMinimumWidth(84)
        self.count.setAlignment(Qt.AlignCenter)
        minus = button("−", self.count.stepDown)
        plus = button("+", self.count.stepUp)
        for btn in (minus, plus):
            btn.setAutoDefault(False)
            btn.setFixedWidth(36)
        custom.addWidget(minus)
        custom.addWidget(self.count)
        custom.addWidget(plus)
        box.addWidget(self.custom)
        self.plan = label("", "muted")
        box.addWidget(self.plan)
        actions = layout(horizontal=True)
        actions.addStretch()
        self.cancel = button("取消", self.reject)
        self.start = button("开始复习", self.accept, "primary")
        self.start.setDefault(True)
        actions.addWidget(self.cancel)
        actions.addWidget(self.start)
        box.addLayout(actions)
        self.presets["全部" if total < 20 else "20"].setChecked(True)
        self.group.buttonClicked.connect(self.update_plan)
        self.count.valueChanged.connect(self.update_plan)
        self.update_plan()

    def round_size(self):
        choice = self.group.checkedButton().text()
        if choice == "自定义":
            return self.count.value()
        return self.total if choice == "全部" else min(int(choice), self.total)

    def update_plan(self):
        choice = self.group.checkedButton().text()
        custom = choice == "自定义"
        self.custom.setVisible(custom)
        size = self.round_size()
        if choice.isdigit() and int(choice) > self.total:
            text = f"本册仅有 {size} 个单词，本轮全部复习"
        elif choice == "全部":
            text = f"全部复习，共 {size} 个单词"
        elif custom:
            text = f"自定义数量，本轮复习 {size} 个单词"
        else:
            text = f"本轮复习 {size} 个单词"
        self.plan.setText(text)
        self.start.setText(f"开始复习（{size} 个）")
        self.box.activate()
        self.resize(self.width(), self.minimumSizeHint().height())


class ReviewPage(SurfaceCard):
    def __init__(self, db, back):
        super().__init__(margin=30, gap=16)
        self.db = db
        self.progress = label("", "muted", True)
        self.box.addWidget(self.progress)
        self.box.addStretch(1)
        self.term = QTextEdit(readOnly=True)
        self.meaning = QTextEdit(readOnly=True)
        for field in (self.term, self.meaning):
            field.setObjectName("flash")
            field.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
            self.box.addWidget(field, 2)
        self.term.setStyleSheet("font-size:32px;font-weight:600;")
        self.meaning.setStyleSheet(f"font-size:19px;color:{ui.MUTED}")
        self.reveal = button("显示中文释义", self.show_answer, "soft")
        self.next = button("下一个", self.complete, "primary", "next")
        self.done = button("返回单词本", back, "primary")
        for btn in (self.reveal, self.next, self.done):
            btn.setMinimumWidth(180)
            self.box.addWidget(btn, 0, Qt.AlignHCenter)

    def reset(self):
        self.words = []
        self.current = None
        self.revealed = False
        self.completed = 0

    def start(self, book_id, count):
        self.reset()
        self.book_id = book_id
        self.words = self.db.review_words(book_id, count)
        if not self.words:
            return False
        self.show_current()
        return True

    def show_current(self):
        total = len(self.words)
        left = total - self.completed
        self.current = self.words[self.completed] if left else None
        self.revealed = False
        self.next.hide()
        self.reveal.setVisible(bool(left))
        self.done.setVisible(not left)
        self.progress.setText(f"本轮复习    {self.completed + 1} / {total}" if left
                              else f"本轮复习完成    {total} / {total}")
        self.term.setPlainText(self.current["word"] if left else f"已复习 {self.completed} 个单词")
        self.term.setAlignment(Qt.AlignCenter)
        self.meaning.clear()

    def show_answer(self):
        if self.current:
            self.revealed = True
            self.meaning.setPlainText(self.current["meaning_zh"])
            self.meaning.selectAll()
            self.meaning.setAlignment(Qt.AlignCenter)
            self.meaning.moveCursor(self.meaning.textCursor().MoveOperation.Start)
            self.reveal.hide()
            self.next.show()

    def complete(self):
        if self.current and self.revealed:
            if not self.db.complete(self.book_id, self.current["id"], self.current["times"]):
                self.progress.setText("词条已变化，请退出后重新开始复习")
                return
            self.completed += 1
            self.show_current()
