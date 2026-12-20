"""カード（見出し・説明・右端コントロール・折りたたみ本体）と、本体内の 1 行。"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QToolButton, QVBoxLayout, QWidget

from .basics import PlainLabel, hline
from .help_badge import HelpBadge


def row_widget(label: str, widget: QWidget, hint: str = "", help: str = "") -> QWidget:
    """「ラベル | 右寄せコントロール」の 1 行。"""
    w = QWidget()
    h = QHBoxLayout(w); h.setContentsMargins(0, 5, 0, 5); h.setSpacing(12)
    col = QVBoxLayout(); col.setSpacing(1)
    if help:
        top = QHBoxLayout(); top.setSpacing(6)
        top.addWidget(PlainLabel(label)); top.addWidget(HelpBadge(help)); top.addStretch(1)
        col.addLayout(top)
    else:
        col.addWidget(PlainLabel(label))
    if hint:
        col.addWidget(PlainLabel(hint, "muted"))
    h.addLayout(col, 1)
    h.addWidget(widget, 0, Qt.AlignRight | Qt.AlignVCenter)
    return w


class Rows(QWidget):
    """行を縦に積むだけの本体（ポップアップの中身。Card の本体と同じ row/add/add_layout を持つ）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("page_body")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(0, 0, 0, 0); self.body.setSpacing(6)

    def row(self, label: str, widget: QWidget, hint: str = "", help: str = "") -> None:
        self.body.addWidget(row_widget(label, widget, hint, help))

    def add(self, widget: QWidget) -> None:
        self.body.addWidget(widget)

    def add_layout(self, layout) -> None:
        self.body.addLayout(layout)


class Card(QFrame):
    def __init__(self, title: str, desc: str = "", control: QWidget | None = None, collapsible: bool = False,
                 expanded: bool = False, parent: QWidget | None = None, help: str = "") -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._collapsible = collapsible
        self._has_body = False
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12); root.setSpacing(0)
        head = QHBoxLayout(); head.setSpacing(12)
        self.chevron = QToolButton()
        self.chevron.setProperty("role", "chevron")
        self.chevron.setCursor(Qt.PointingHandCursor)
        self.chevron.setVisible(False)
        self.chevron.clicked.connect(lambda: self.set_expanded(not self.body_box.isVisible()))
        head.addWidget(self.chevron)
        texts = QVBoxLayout(); texts.setSpacing(2)
        self.title = PlainLabel(title, "card_title")
        self.desc = PlainLabel(desc, "muted")
        if help:
            trow = QHBoxLayout(); trow.setSpacing(6)
            trow.addWidget(self.title); trow.addWidget(HelpBadge(help)); trow.addStretch(1)
            texts.addLayout(trow)
        else:
            texts.addWidget(self.title)
        texts.addWidget(self.desc)
        head.addLayout(texts, 1)
        # 親が付く前に setVisible(True) すると一瞬トップレベル窓として表示される（大量の窓が開く不具合）。
        # 隠すだけにする（親の無い部品を表示状態にしない）。
        if not desc:
            self.desc.setVisible(False)
        self.status = PlainLabel("", "muted")
        self.status.setWordWrap(False)
        self.status.setVisible(False)
        head.addWidget(self.status, 0, Qt.AlignVCenter)
        self.control = control
        if control is not None:
            head.addWidget(control, 0, Qt.AlignVCenter)
        root.addLayout(head)
        self.body_box = QWidget()
        bl = QVBoxLayout(self.body_box)
        bl.setContentsMargins(0, 10, 0, 0); bl.setSpacing(0)
        bl.addWidget(hline())
        self.body = QVBoxLayout(); self.body.setSpacing(6)
        self.body.setContentsMargins(0, 8, 0, 0)
        bl.addLayout(self.body)
        root.addWidget(self.body_box)
        self.body_box.setVisible(False)
        self._want_expanded = expanded

    def set_status(self, text: str) -> None:
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def set_expanded(self, on: bool) -> None:
        self._want_expanded = on
        if not self._has_body:
            return
        if not self._collapsible:
            on = True
        self.body_box.setVisible(on)
        self.chevron.setText("▾" if on else "▸")

    def set_body_enabled(self, on: bool) -> None:
        self.body_box.setEnabled(on)

    def row(self, label: str, widget: QWidget, hint: str = "", help: str = "") -> None:
        """本体に「ラベル | 右寄せコントロール」の 1 行を足す。"""
        self._ensure_body()
        self.body.addWidget(row_widget(label, widget, hint, help))

    def add(self, widget: QWidget) -> None:
        self._ensure_body()
        self.body.addWidget(widget)

    def add_layout(self, layout) -> None:
        self._ensure_body()
        self.body.addLayout(layout)

    def _ensure_body(self) -> None:
        if not self._has_body:
            self._has_body = True
            self.chevron.setVisible(self._collapsible)
            self.set_expanded(self._want_expanded)
