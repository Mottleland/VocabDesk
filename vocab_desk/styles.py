from PySide6.QtCore import Qt, QSize, QPoint
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap, QIcon
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout,
                               QLabel, QLineEdit, QListView, QPushButton, QStyledItemDelegate,
                               QVBoxLayout, QWidget)

BLUE, INK, MUTED = "#3978D5", "#252A34", "#687589"
WHITE, TINT, LINE = "#FFFFFF", "#EAF2FF", "#E7EAF0"
ACCENTS = [(BLUE, TINT), ("#7860BE", "#F0EBFF"), ("#268980", "#E3F6F3"),
           ("#BA6082", "#FEEDF3")]
QSS = f"""
QToolTip {{background:white;color:{INK};border:1px solid #CAD8EE;padding:8px;}}
QWidget {{color:{INK}; font-family:"Microsoft YaHei UI","Segoe UI"; font-size:14px;}}
QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget, QLabel {{background:transparent; border:none;}}
QLabel#brand {{font-size:19px; font-weight:700;}}
QLabel#heading {{font-size:25px; font-weight:700;}}
QLabel#title {{font-size:16px; font-weight:600;}}
QLabel#muted {{color:{MUTED};font-size:13px;}}
QLabel#badge {{color:{BLUE};background:{TINT};border-radius:10px;padding:3px 10px;font-size:12px;}}
QFrame#card, QFrame#book {{background:rgba(255,255,255,238);border:1px solid rgba(255,255,255,248);border-radius:18px;}}
QFrame#folded {{background:rgba(255,255,255,238);border:0;border-radius:12px;}}
QFrame#book:hover, QFrame#book:focus {{background:white;border-color:#A7C8F9;}}
QPushButton, QComboBox {{border:1px solid transparent;background:rgba(255,255,255,188);
    padding:6px 13px;min-height:21px;border-radius:10px;}}
QPushButton:hover, QComboBox:hover {{background:{TINT};color:{BLUE};}}
QPushButton:focus {{border-color:#94B8EE;}}
QPushButton#primary {{color:white;background:{BLUE};font-weight:600;}}
QPushButton#primary:hover {{background:#2D68C1;}}
QPushButton#soft, QPushButton:checked {{background:{TINT};color:#275FAE;}}
QPushButton#soft:hover, QPushButton:checked:hover {{background:#DCEAFF;}}
QPushButton#quantity {{padding:6px 3px;background:#F3F6FA;}}
QPushButton#quantity:hover {{background:{TINT};}}
QPushButton#quantity:checked {{background:{BLUE};color:white;font-weight:600;}}
QPushButton#quiet, QPushButton#danger {{color:{MUTED};background:transparent;padding:3px 8px;}}
QPushButton#quiet:hover {{color:{BLUE};background:{TINT};}}
QPushButton#danger {{color:#BF5252;}}
QPushButton#danger:hover {{background:#FFF0F0;}}
QPushButton#remove {{background:#C44750;color:white;font-weight:600;}}
QPushButton#remove:hover {{background:#AC3540;}}
QPushButton#fold, QPushButton#fold:checked {{background:transparent;color:{INK};
    text-align:left;font-size:16px;font-weight:600;padding:2px 0;}}
QPushButton#fold:hover {{color:{BLUE};}}
QFrame#inline {{background:{TINT};border-radius:12px;}}
QFrame#inline QLineEdit, QFrame#inline QTextEdit {{background:white;}}
QSpinBox {{background:white;border:1px solid #D5DFED;border-radius:8px;padding:6px 10px;}}
QPushButton#new {{background:rgba(255,255,255,115);border:1px dashed #A9BED9;min-height:158px;
    border-radius:18px;color:#366AB2;font-size:16px;font-weight:600;}}
QPushButton#new:hover {{background:rgba(255,255,255,210);border-color:{BLUE};}}
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#soft:disabled,
QPushButton#danger:disabled, QPushButton#quiet:disabled {{color:#8995A9;background:#F2F4F8;}}
QLineEdit, QTextEdit, QComboBox#sort {{background:#F8FAFD;border:1px solid {LINE};
    border-radius:10px;padding:6px 10px;selection-background-color:{BLUE};}}
QLineEdit {{min-height:22px;}}
QLineEdit:focus, QTextEdit:focus {{border-color:#85B2F3;background:white;}}
QComboBox {{padding-right:22px;}}
QComboBox::drop-down {{border:0;width:20px;}}
QListView#options, QMenu {{background:white;border:1px solid {LINE};border-radius:12px;
    selection-background-color:{TINT};selection-color:{INK};padding:5px;outline:none;}}
QMenu::item {{padding:7px 12px;border-radius:7px;}}
QListView#options::item {{padding:0 10px;height:34px;border-radius:7px;}}
QMenu::item:selected, QListView#options::item:selected {{background:{TINT};color:#275FAE;}}
QListView#options::item:hover {{background:#F2F6FD;}}
QTreeWidget {{background:transparent;border:0;outline:none;}}
QTreeWidget::item {{border:none;padding:5px;}}
QTreeWidget::item:selected {{background:{TINT};color:{INK};}}
QTreeWidget::item:hover {{background:#F2F6FD;}}
QScrollBar:vertical {{background:transparent;width:7px;}}
QScrollBar::handle:vertical {{background:#CFD7E4;border-radius:3px;min-height:24px;}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{height:0;}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{background:transparent;}}
QTextEdit#flash {{background:transparent;border:none;}}
"""

TEXT_ONLY = f"""
QMainWindow, QWidget {{background:transparent; border:none; color:{INK};
    font-family:"Microsoft YaHei UI","Segoe UI";font-size:14px;outline:none;}}
QLabel#brand, QLabel#title, QPushButton#fold {{font-size:16px;font-weight:600;}}
QLabel#heading {{font-size:21px;font-weight:700;}}
QLabel#muted {{font-size:13px;}}
QPushButton, QComboBox, QLineEdit, QTextEdit {{padding:4px 2px;min-height:21px;}}
QPushButton#fold {{text-align:left;}}
QPushButton#primary, QPushButton:checked, QPushButton:hover, QTreeWidget::item:selected {{
    color:#155ABB;font-weight:600;}}
QPushButton#danger {{color:#B52B36;}}
QPushButton:disabled {{color:#747B88;}}
QTreeWidget::item {{padding:4px;}}
QComboBox::drop-down, QScrollBar:vertical {{width:0;}}
QListView#options, QMenu {{background:white;border:1px solid {LINE};padding:5px;}}
QListView#options::item:selected, QMenu::item:selected {{background:{TINT};}}
QMenu::item {{padding:6px;}}
"""


def style_text_mode(root, enabled):
    for card in root.findChildren(SurfaceCard):
        card.graphicsEffect().setEnabled(not enabled and card.objectName() != "folded")
    for widget in root.findChildren(QLabel):
        if not widget.pixmap().isNull() and widget.objectName() != "logo":
            widget.setVisible(not enabled)
    for btn in root.findChildren(QPushButton):
        if enabled and not btn.icon().isNull():
            btn.setProperty("savedIcon", btn.icon())
            btn.setIcon(QIcon())
            if btn.toolTip() == "单词本选项":
                btn.setText("管理")
        elif not enabled and btn.property("savedIcon") is not None:
            btn.setIcon(btn.property("savedIcon"))
            btn.setProperty("savedIcon", None)
            if btn.toolTip() == "单词本选项":
                btn.setText("")


PATHS = {
    "gear": "M10 2H14L15 5L17 6L20 5L22 9L20 11V13L22 15L20 19L17 18L15 19L14 22H10L9 19L7 18L4 19L2 15L4 13V11L2 9L4 5L7 6L9 5ZM16 12A4 4 0 1 1 8 12A4 4 0 1 1 16 12",
    "book": "M12 6Q7 3 2 5V19Q7 17 12 20Q17 17 22 19V5Q17 3 12 6V20",
    "notebook": "M6 3H19Q21 3 21 5V19Q21 21 19 21H6Q4 21 4 19V5Q4 3 6 3M8 3V21M12 8H17",
    "pin": "M8 3H16L15 10L19 14V15H5V14L9 10ZM12 15V22",
    "plus": "M4 12H20M12 4V20",
    "back": "M20 12H4M11 5L4 12L11 19",
    "next": "M4 12H20M13 5L20 12L13 19",
    "down": "M5 9L12 16L19 9",
    "up": "M5 15L12 8L19 15",
    "search": "M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10M15 15L21 21",
    "review": "M21 10A9 9 0 1 0 20 16M21 4V10H15M12 7V12L15 14",
    "more": "M5 12h.3M12 12h.3M19 12h.3",
    "clock": "M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M12 7V12L15 14",
}


def icon(name, color=BLUE, size=18):
    stroke = 3 if name == "more" else 1.8
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path d="{PATHS[name]}" fill="none" stroke="{color}" stroke-width="{stroke}" '
           'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    pix = QPixmap(size * 3, size * 3)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pix)


def label(text="", role="", center=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(role)
    if center:
        widget.setAlignment(Qt.AlignCenter)
    return widget


def button(text, slot=None, role="", symbol=None):
    widget = QPushButton(text)
    widget.setObjectName(role)
    widget.setCursor(Qt.PointingHandCursor)
    if slot:
        widget.clicked.connect(slot)
    if symbol:
        widget.setIcon(icon(symbol, WHITE if role == "primary" else BLUE))
        widget.setIconSize(QSize(18, 18))
    return widget


def layout(parent=None, horizontal=False, margin=0, gap=10):
    box = QHBoxLayout(parent) if horizontal else QVBoxLayout(parent)
    box.setContentsMargins(margin, margin, margin, margin)
    box.setSpacing(gap)
    return box


class Selector(QComboBox):
    def __init__(self):
        super().__init__()
        view = QListView()
        view.setObjectName("options")
        view.setMouseTracking(True)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setView(view)
        self.setMaxVisibleItems(10)
        popup = view.window()
        popup.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WA_TranslucentBackground)
        popup.setFrameShape(QFrame.NoFrame)
        popup.setObjectName("choicePopup")
        popup.setStyleSheet("QFrame#choicePopup {border:none;background:transparent;padding:0;}")
        view.setItemDelegate(QStyledItemDelegate(view))

    def showPopup(self):
        view = self.view()
        height = 34 * min(self.count(), self.maxVisibleItems()) + 12
        view.setFixedHeight(height)
        view.setGridSize(QSize(self.width() - 12, 34))
        super().showPopup()
        popup = view.window()
        popup.layout().setContentsMargins(0, 0, 0, 0)
        popup.resize(self.width(), popup.minimumSizeHint().height())
        view.doItemsLayout()
        below = self.mapToGlobal(QPoint(0, self.height() + 4))
        if below.y() + popup.height() > self.screen().availableGeometry().bottom():
            below = self.mapToGlobal(QPoint(0, -popup.height() - 4))
        popup.move(below)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.window().property("textOnly"):
            return
        painter = QPainter(self)
        icon("down", MUTED).paint(painter, self.width()-24, (self.height()-16)//2, 16, 16)
        painter.end()


class Background(QWidget):
    def paintEvent(self, event):
        if getattr(self, "text_only", False):
            return
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        for pos, color in [(0, "#E2F5FA"), (.52, "#F0EFF8"), (1, "#FAEAF0")]:
            gradient.setColorAt(pos, QColor(color))
        painter = QPainter(self)
        painter.fillRect(self.rect(), gradient)
        painter.end()


class SurfaceCard(QFrame):
    def __init__(self, role="card", margin=16, gap=10):
        super().__init__()
        self.setObjectName(role)
        self.box = layout(self, margin=margin, gap=gap)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setOffset(0, 3)
        shadow.setBlurRadius(14)
        shadow.setColor(QColor(46, 64, 107, 17))
        self.setGraphicsEffect(shadow)


class Dialog(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setStyleSheet(QSS)
        self.setFixedWidth(378)
        background = Background()
        layout(self).addWidget(background)
        card = SurfaceCard(margin=18, gap=14)
        layout(background, margin=12).addWidget(card)
        self.box = card.box


def prompt(parent, title, message, action, *, danger=False, initial=None, cancel=True, cancel_text="取消"):
    dialog = Dialog(parent, title)
    dialog.box.addWidget(label(title, "title"))
    body = label(message)
    body.setWordWrap(True)
    dialog.box.addWidget(body)
    if initial is not None:
        field = QLineEdit(initial)
        field.selectAll()
        dialog.box.addWidget(field)
    actions = layout(horizontal=True)
    actions.addStretch()
    if cancel:
        dismiss = button(cancel_text, dialog.reject, "quiet")
        actions.addWidget(dismiss)
        if danger:
            dismiss.setDefault(True)
    accept = button(action, dialog.accept, "remove" if danger else "primary")
    accept.setAutoDefault(not danger)
    accept.setDefault(not danger)
    actions.addWidget(accept)
    dialog.box.addLayout(actions)
    accepted = dialog.exec() == QDialog.Accepted
    result = field.text() if accepted and initial is not None else accepted
    dialog.deleteLater()
    return result
