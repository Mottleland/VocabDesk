import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu, QPushButton

from vocab_desk.config import load_config
from vocab_desk.database import Database
from vocab_desk.main_window import MainWindow, NotebookCard, ReviewDialog


class WindowCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Database(Path(directory.name) / "test.db")
        self.addCleanup(self.db.close)
        self.path = Path(directory.name) / "config.json"
        self.win = MainWindow(self.db, load_config(self.path), self.path)
        self.addCleanup(self.close_window)
        self.win.show()
        self.app.processEvents()
        self.w = self.win.detail
        self.book = self.db.books("英语")[0]
        self.confirm = self.enterContext(patch("vocab_desk.styles.prompt",
                                              side_effect=lambda _, title, *args, **kw: title != "翻译失败"))
        self.lookup = self.enterContext(patch("vocab_desk.translator.translate", return_value="苹果"))

    def close_window(self):
        self.win.close()
        for worker in list(self.w.workers):
            worker.wait()
        self.app.processEvents()
        self.win.deleteLater()

    def wait(self):
        for _ in range(200):
            QTest.qWait(10)
            if not self.w.busy and not self.w.guard.isActive() and not self.w.workers:
                return
        self.fail("查询未结束")


class WindowTest(WindowCase):
    def test_book_actions(self):
        with patch("vocab_desk.styles.prompt", side_effect=["阅读", "考试"]):
            self.win.name_book()
            menu, = self.win.area.widget().findChildren(QMenu)
            menu.actions()[0].trigger()
        book = self.db.books("英语")[1]
        self.assertEqual(book["name"], "考试")
        self.db.add("英语", "test", "测试", book["id"])
        menu, = self.win.area.widget().findChildren(QMenu)
        menu.actions()[1].trigger()
        self.assertEqual(len(self.db.books("英语")), 1)
        self.assertEqual(self.db.duplicate("英语", "test")["notebook_id"], self.book["id"])

    def test_time_order_and_legacy_phrase(self):
        self.db.add("英语", "Washington, D.C.", "华盛顿")
        self.db.add("英语", "desk", "书桌")
        self.win.open_book(self.book)
        w = self.w
        self.assertEqual(w.tree.topLevelItem(0).text(0), "desk")
        w.sort.setCurrentIndex(1)
        w.tree.setCurrentItem(w.tree.topLevelItem(0))
        w.edit_button.click()
        w.inline.meaning.setPlainText("华盛顿特区")
        w.inline.save.click()
        self.assertEqual(w.tree.topLevelItem(0).text(1), "华盛顿特区")

    def test_dashboard(self):
        win = self.win
        self.assertFalse(win.dashboard.findChildren(QLineEdit))
        self.db.create_book("法语", "阅读")
        win.language.setCurrentText("法语")
        self.app.processEvents()
        cards = win.area.widget().findChildren(NotebookCard)
        self.assertEqual([card.name for card in cards], ["默认单词本", "阅读"])
        self.assertFalse(cards[0].geometry().intersects(cards[1].geometry()))
        QTest.mouseClick(cards[1], Qt.LeftButton)
        self.assertEqual(self.w.book["name"], "阅读")
        self.assertFalse(win.language.isVisible())
        win.back.click()
        self.assertIs(win.stack.currentWidget(), win.dashboard)
        win.pin.click()
        self.assertFalse(win.windowFlags() & Qt.WindowStaysOnTopHint)
        win.resize(350, 500)
        win.close()
        settings = load_config(self.path)
        self.assertFalse(settings["topmost"])
        self.assertEqual(settings["language"], "法语")
        self.assertTrue(settings["geometry"].startswith("350x500"))

    def test_single_and_edit(self):
        self.win.open_book(self.book)
        w = self.w
        self.assertFalse(w.form.isVisible())
        w.caption.click()
        self.assertTrue(w.form.isVisible())
        w.word.setText(" ,apple， ")
        w.query_button.click()
        self.wait()
        self.lookup.assert_called_once_with("apple", "en")
        self.assertEqual(w.fields(), ("apple", "苹果"))
        self.assertEqual(w.tree.topLevelItemCount(), 0)
        w.meaning.setPlainText("苹果" * 500)
        w.save_button.click()
        w.search.setText("none")
        self.assertEqual(w.tree.topLevelItemCount(), 0)
        w.search.setText("苹果")
        w.tree.setCurrentItem(w.tree.topLevelItem(0))
        w.edit_button.click()
        self.assertEqual(w.fields()[1], "苹果" * 500)
        self.assertFalse(w.form.isVisible())
        w.inline.word.setText("fruit")
        w.inline.save.click()
        w.tree.setCurrentItem(w.tree.topLevelItem(0))
        self.confirm.side_effect = [False, True]
        w.delete_button.click()
        self.assertEqual(w.tree.topLevelItemCount(), 1)
        w.delete_button.click()
        self.assertEqual(w.tree.topLevelItemCount(), 0)

    def test_full_tooltip_on_both_columns(self):
        self.win.resize(400, 600)
        self.db.add("英语", "long-word-" * 10, "长释义" * 50 + "\n末尾 <test>")
        self.win.open_book(self.book)
        item = self.w.tree.topLevelItem(0)
        self.assertNotIn("末尾", item.text(1))
        self.assertEqual(item.toolTip(0), item.toolTip(1))
        self.assertIn("末尾 &lt;test&gt;", item.toolTip(0))
        self.assertIn("long-word-", item.toolTip(1))

    def test_inline_edit_preserves_draft_and_cancel(self):
        self.db.add("英语", "apple", "苹果")
        self.db.add("英语", "pear", "梨")
        self.win.resize(400, 600)
        self.win.open_book(self.book)
        w = self.w
        self.assertEqual((self.win.minimumWidth(), self.win.minimumHeight()), (350, 500))
        w.arrow.click()
        w.word.setText("draft")
        w.meaning.setPlainText("草稿")
        w.caption.click()
        self.assertFalse(w.form.isVisible())
        self.app.processEvents()
        item = w.tree.topLevelItem(0)
        pos = w.tree.visualItemRect(item).center()
        QTest.mouseClick(w.tree.viewport(), Qt.LeftButton, pos=pos)
        QTest.mouseDClick(w.tree.viewport(), Qt.LeftButton, pos=pos)
        QTest.qWait(40)
        self.assertIs(w.tree.itemWidget(item, 0), w.inline)
        self.assertEqual(w.inline.fields(), ("pear", "梨"))
        self.assertTrue(w.inline.rect().contains(w.inline.save.geometry()))
        self.assertFalse(w.form.isVisible())
        w.inline.word.setText("APPLE")
        w.inline.query.click()
        self.wait()
        self.assertEqual(w.inline.fields(), ("APPLE", "苹果"))
        w.inline.save.click()
        self.assertIn("已存在", w.status.text())
        w.inline.cancel.click()
        self.assertIsNone(w.inline)
        self.assertEqual(self.db.duplicate("英语", "pear")["meaning_zh"], "梨")
        w.caption.click()
        self.assertEqual(w.fields(), ("draft", "草稿"))

    def choose_review(self):
        self.w.review.click()
        dialog = self.app.activeModalWidget()
        self.assertIsInstance(dialog, ReviewDialog)
        return dialog

    def test_popup_geometry_and_selection(self):
        self.win.resize(400, 600)
        for combo in (self.win.language, self.w.sort):
            if combo is self.w.sort:
                self.win.open_book(self.db.books(self.win.language.currentText())[0])
            combo.showPopup()
            QTest.qWait(80)
            view = combo.view()
            self.assertTrue(view.window().windowFlags() & Qt.NoDropShadowWindowHint)
            last = combo.count() - 1
            rect = view.visualRect(combo.model().index(last, 0))
            self.assertTrue(view.viewport().rect().contains(rect))
            QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=rect.center())
            self.assertEqual(combo.currentIndex(), last)

    def test_review_small_book(self):
        for word in ["one", "two"]:
            self.db.add("英语", word, "测试")
        self.win.open_book(self.book)
        dialog = self.choose_review()
        self.assertTrue(dialog.presets["全部"].isChecked())
        self.assertFalse(dialog.custom.isVisible())
        dialog.presets["自定义"].click()
        dialog.count.setValue(1)
        self.assertEqual(dialog.round_size(), 1)
        dialog.presets["20"].click()
        self.assertFalse(dialog.custom.isVisible())
        self.assertIn("仅有 2", dialog.plan.text())
        dialog.start.click()
        self.assertEqual(len(self.win.review.words), 2)

    def test_review_options(self):
        self.win.open_book(self.book)
        self.assertFalse(self.w.review.isEnabled())
        for i in range(53):
            self.db.add("英语", str(i), "测试")
        self.w.refresh()
        dialog = self.choose_review()
        self.assertTrue(dialog.presets["20"].isChecked())
        self.assertEqual(dialog.round_size(), 20)
        self.assertFalse(dialog.custom.isVisible())
        for text, n in [("10", 10), ("50", 50), ("20", 20), ("全部", 53)]:
            dialog.presets[text].click()
            self.assertEqual(dialog.round_size(), n)
            self.assertFalse(dialog.custom.isVisible())
            self.assertIn(str(n), dialog.plan.text())
            self.assertIn(str(n), dialog.start.text())
        dialog.presets["自定义"].click()
        self.assertTrue(dialog.custom.isVisible())
        dialog.count.setValue(53)
        self.assertEqual((dialog.count.minimum(), dialog.count.maximum()), (1, 53))
        buttons = {b.text(): b for b in dialog.findChildren(QPushButton)}
        buttons["+"].click()
        self.assertEqual(dialog.count.value(), 53)
        buttons["−"].click()
        self.assertEqual(dialog.count.value(), 52)
        dialog.count.setValue(1)
        buttons["−"].click()
        self.assertEqual(dialog.count.value(), 1)
        dialog.count.setValue(7)
        self.assertTrue(dialog.presets["自定义"].isChecked())
        self.assertEqual(dialog.round_size(), 7)
        dialog.presets["10"].click()
        self.assertEqual(dialog.round_size(), 10)
        dialog.presets["自定义"].click()
        self.assertEqual(dialog.round_size(), 7)
        dialog.cancel.click()
        self.assertTrue(self.w.isVisible())
        self.assertTrue(all(row["last_reviewed_at"] is None for row in self.db.search("英语")))
        dialog = self.choose_review()
        dialog.presets["10"].click()
        dialog.start.click()
        r = self.win.review
        for _ in range(10):
            r.reveal.click()
            r.next.click()
        self.assertIn("10 / 10", r.progress.text())
        self.assertEqual(sum(row["review_count"] for row in self.db.search("英语")), 10)

    def test_review_fixed_round_and_exit(self):
        for word in ["a", "b", "c"]:
            self.db.add("英语", word, "测试")
        self.win.open_book(self.book)
        dialog = self.choose_review()
        dialog.presets["自定义"].click()
        dialog.count.setValue(2)
        dialog.start.click()
        r = self.win.review
        self.assertIn("1 / 2", r.progress.text())
        first, second = r.words
        r.reveal.click()
        self.assertIsNone(self.db.duplicate("英语", first["word"])["last_reviewed_at"])
        with patch.object(self.db, "complete", return_value=False):
            r.next.click()
            self.assertEqual(r.completed, 0)
            self.assertEqual(r.current, first)
        r.next.click()
        r.next.click()
        self.assertEqual(r.current, second)
        self.assertIn("2 / 2", r.progress.text())
        r.reveal.click()
        self.win.back.click()
        self.assertEqual(r.words, [])
        self.assertEqual(self.db.duplicate("英语", first["word"])["review_count"], 1)
        self.assertIsNone(self.db.duplicate("英语", second["word"])["last_reviewed_at"])
        self.choose_review().start.click()
        self.assertEqual(r.words[-1]["id"], first["id"])
        for _ in range(3):
            r.reveal.click()
            r.next.click()
        self.assertIn("本轮复习完成", r.progress.text())
        self.assertIn("3 / 3", r.progress.text())
        self.assertTrue(r.done.isVisible())

    def test_transparency_and_short_layout(self):
        win = self.win
        win.resize(350, 500)
        self.db.add("英语", "desk", "书桌")
        win.open_book(self.book)
        w = self.w
        QTest.qWait(70)
        self.assertEqual((win.width(), win.height()), (350, 500))
        w.caption.click()
        w.word.setText("draft")
        QTest.qWait(60)
        self.assertTrue(w.save_button.isVisible())
        self.assertTrue(w.listing.isVisible())
        self.assertTrue(w.rect().contains(w.editor.geometry()))
        w.caption.click()
        win.transparent.click()
        QTest.qWait(120)
        self.assertTrue(win.windowFlags() & Qt.FramelessWindowHint)
        self.assertTrue(w.tree.isVisible())
        self.assertFalse(w.listing.graphicsEffect().isEnabled())
        self.assertEqual(win.grab().toImage().pixelColor(3, 3).alpha(), 0)
        QTest.keyClick(win, Qt.Key_Escape)
        QTest.qWait(80)
        self.assertFalse(win.windowFlags() & Qt.FramelessWindowHint)
        self.assertTrue(w.listing.graphicsEffect().isEnabled())
        self.assertEqual(w.word.text(), "draft")
        self.assertEqual(win.grab().toImage().pixelColor(3, 3).alpha(), 255)

    def test_review_and_layout(self):
        self.db.add("英语", "word", "释义")
        self.win.open_book(self.book)
        for size in [(400,600), (760,720)]:
            self.win.resize(*size)
            self.app.processEvents()
            self.assertTrue(self.w.rect().contains(self.w.listing.geometry()))
            self.assertFalse(self.w.editor.geometry().intersects(self.w.listing.geometry()))
            self.assertGreater(self.w.tree.height(), 40)
            self.assertTrue(30 <= self.w.editor.height() <= 36)
            folded = self.w.listing.height()
            self.w.caption.click()
            QTest.qWait(40)
            self.assertGreater(folded - self.w.listing.height(), 140)
            self.w.arrow.click()
            QTest.qWait(40)
            self.assertEqual(self.w.listing.height(), folded)
        dialog = self.choose_review()
        self.assertEqual(dialog.round_size(), 1)
        self.assertIn("全部复习", dialog.plan.text())
        dialog.start.click()
        r = self.win.review
        self.assertEqual(r.meaning.toPlainText(), "")
        r.reveal.click()
        self.assertEqual(r.meaning.toPlainText(), "释义")
        self.win.back.click()
        self.assertEqual(self.db.minimum(self.book["id"]), 0)
        self.choose_review().start.click()
        r.reveal.click()
        r.next.click()
        r.next.click()
        self.assertEqual(self.db.minimum(self.book["id"]), 1)
        self.assertTrue(r.done.isVisible())
        r.done.click()
        self.assertTrue(self.w.isVisible())
