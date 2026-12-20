"""ページ共通の基底（スクロール領域・見出し・カード追加）。"""
from __future__ import annotations

import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from ..widgets.basics import PlainLabel
from ..widgets.binder import Binder
from ..widgets.card import Card


class Page(QScrollArea):
    title_key = ""

    def __init__(self, app, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self.t = app.i18n.t
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget(); body.setObjectName("page_body")
        self.setWidget(body)
        self.col = QVBoxLayout(body)
        self.col.setContentsMargins(28, 24, 28, 28); self.col.setSpacing(10)
        self.binder = Binder(app.config, self)
        self.col.addWidget(PlainLabel(self.t("menu." + self.title_key), "title"))
        self.col.addSpacing(6)
        self.build()
        self.col.addStretch(1)

    def build(self) -> None:
        raise NotImplementedError

    def watch(self, signal, fn) -> None:
        """外部オブジェクトのシグナルを購読する。ページが破棄された後は呼ばれない（ページの再構築に安全）。"""
        def call(*a):
            if shiboken6.isValid(self):
                fn(*a)
        signal.connect(call)
        self.destroyed.connect(lambda *_: _safe_disconnect(signal, call))

    def section(self, text: str) -> None:
        self.col.addSpacing(10)
        self.col.addWidget(PlainLabel(text.upper(), "section"))

    def add_card(self, title: str, desc: str = "", control: QWidget | None = None, **kw) -> Card:
        c = Card(title, desc, control, **kw)
        self.col.addWidget(c)
        return c

    def note(self, text: str, role: str = "muted") -> PlainLabel:
        lab = PlainLabel(text, role)
        self.col.addWidget(lab)
        return lab


def _safe_disconnect(signal, fn) -> None:
    try:
        signal.disconnect(fn)
    except (RuntimeError, TypeError):
        pass
