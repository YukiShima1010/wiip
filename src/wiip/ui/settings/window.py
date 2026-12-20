"""設定ウィンドウ: DWM の Acrylic の上に、テーマ色の薄い色かぶせ。サイドバー + 6 ページ。"""
from __future__ import annotations

import logging

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from .. import style
from ..glass_window import GlassWindow
from .pages.about import AboutPage
from .pages.features import FeaturesPage
from .pages.general import GeneralPage
from .pages.language import LanguagePage
from .pages.shortcuts import ShortcutsPage
from .pages.theme import ThemePage

log = logging.getLogger("wiip.settings")
PAGES = [("theme", ThemePage, ""), ("features", FeaturesPage, ""), ("shortcuts", ShortcutsPage, ""),
         ("language", LanguagePage, ""), ("settings", GeneralPage, ""), ("about", AboutPage, "")]


class NavButton(QPushButton):
    def __init__(self, glyph: str, text: str) -> None:
        super().__init__()
        self.setCheckable(True)
        self.setProperty("role", "nav")
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0); lay.setSpacing(12)
        ic = QLabel(glyph); ic.setObjectName("nav_icon"); ic.setFixedWidth(20)
        ic.setAttribute(Qt.WA_TransparentForMouseEvents)
        tx = QLabel(text); tx.setAttribute(Qt.WA_TransparentForMouseEvents); tx.setTextFormat(Qt.PlainText)
        lay.addWidget(ic); lay.addWidget(tx, 1)
        self.setFixedHeight(38)


class SettingsWindow(GlassWindow):
    def __init__(self, app) -> None:
        super().__init__(app, "settings_root")
        self.setWindowTitle("wiip")
        self.resize(940, 660)
        self.setMinimumSize(860, 560)
        self._index = 0
        self._content: QWidget | None = None
        self._pending = False
        self.apply_theme(app.themes.current, rebuild=False)
        self._build()
        app.i18n.language_changed.connect(lambda _c: self._schedule_rebuild())

    # ---- 構築 ----
    def _refresh_logo(self) -> None:
        lg = getattr(self, "logo", None)
        if lg is not None:
            lg.setPixmap(self.app.qapp.windowIcon().pixmap(24, 24))

    def set_app_icon(self, icon) -> None:
        super().set_app_icon(icon)
        self._refresh_logo()

    def _build(self) -> None:
        if self._content is not None:
            self._content.setParent(None)
            self._content.deleteLater()
        t = self.app.i18n.t
        root = QWidget()
        outer = QHBoxLayout(root); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        side = QFrame(); side.setObjectName("sidebar"); side.setFixedWidth(208)
        sl = QVBoxLayout(side); sl.setContentsMargins(12, 16, 12, 12); sl.setSpacing(4)
        title = QLabel("wiip"); title.setProperty("role", "title")
        self.logo = QLabel(); self.logo.setFixedSize(24, 24)
        self._refresh_logo()
        brand = QHBoxLayout(); brand.setContentsMargins(8, 0, 0, 12); brand.setSpacing(8)
        brand.addWidget(self.logo); brand.addWidget(title); brand.addStretch(1)
        sl.addLayout(brand)
        self.stack = QStackedWidget()
        group = QButtonGroup(self); group.setExclusive(True)
        self.pages: list[QWidget] = []
        for i, (key, cls, glyph) in enumerate(PAGES):
            b = NavButton(glyph, t("menu." + key))
            group.addButton(b, i)
            sl.addWidget(b)
            page = cls(self.app)
            self.pages.append(page)
            self.stack.addWidget(page)
        sl.addStretch(1)
        group.idClicked.connect(self.show_page)
        self.group = group
        outer.addWidget(side); outer.addWidget(self.stack, 1)
        lay = self.layout() or QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(root)
        self._content = root
        self.show_page(min(self._index, len(PAGES) - 1))

    def show_page(self, i: int) -> None:
        self._index = i
        self.stack.setCurrentIndex(i)
        btn = self.group.button(i)
        if btn:
            btn.setChecked(True)

    def _schedule_rebuild(self) -> None:
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._rebuild)

    def _rebuild(self) -> None:
        self._pending = False
        self.setWindowTitle("wiip")
        self._build()

    # ---- テーマ ----
    def apply_theme(self, theme=None, rebuild: bool = True) -> None:
        if theme is not None:
            style.set_theme(theme)
        super().apply_theme(theme)
        if rebuild and self._content is not None:
            self._schedule_rebuild()

    def goto(self, page_key: str, **focus) -> None:
        """ページキー（PAGES のキー）へ移る。focus はページの focus_* メソッドへ渡す（ページは毎回引き直す）。"""
        keys = [k for k, _c, _g in PAGES]
        if page_key not in keys:
            return
        i = keys.index(page_key)
        self.show_page(i)
        page = self.pages[i]
        if "action" in focus and hasattr(page, "focus_action"):
            page.focus_action(focus["action"])
        elif focus.get("section") and hasattr(page, "focus_section"):
            page.focus_section(focus["section"])

    def closeEvent(self, e) -> None:        # noqa: N802  破棄せず隠す（再表示を速くする）
        e.ignore()
        self.hide()

    def sizeHint(self) -> QSize:
        return QSize(940, 660)
