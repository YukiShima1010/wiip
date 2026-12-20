"""F17 ハロー: 初回起動のガイド（760×720。ようこそ → テーマ → ショートカット → 体験 → 完了）。"""
from __future__ import annotations

import logging

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from .. import style
from ..glass_window import GlassWindow
from .practice import PracticeCoordinator, PracticeWindow
from .steps import STEP_CLASSES, STEP_KEYS

log = logging.getLogger("wiip.hello")
N_STEPS = len(STEP_CLASSES)


class ProgressDots(QWidget):
    def __init__(self, labels: list[str], index: int) -> None:
        super().__init__()
        self.index = index
        self.setFixedHeight(18)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setToolTip(" → ".join(labels))

    def sizeHint(self) -> QSize:
        return QSize(160, 18)

    def paintEvent(self, _e) -> None:      # noqa: N802
        c = style.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        gap, d = 10.0, 8.0
        cur_w = 24.0
        total = (N_STEPS - 1) * (d + gap) + cur_w
        x = (self.width() - total) / 2
        for i in range(N_STEPS):
            w = cur_w if i == self.index else d
            col = QColor(c["accent"]) if i <= self.index else QColor(c["text2"])
            if i > self.index:
                col.setAlphaF(0.4)
            p.setPen(Qt.NoPen); p.setBrush(col)
            p.drawRoundedRect(QRectF(x, (self.height() - d) / 2, w, d), d / 2, d / 2)
            x += w + gap


class HelloWindow(GlassWindow):
    def __init__(self, app) -> None:
        super().__init__(app, "settings_root")
        self.setWindowTitle(app.i18n.t("hello.title"))
        self.setFixedSize(760, 720)
        self.index = 0
        self.practice: PracticeWindow | None = None
        self.coord = PracticeCoordinator(app)
        self._content: QWidget | None = None
        self._pending = False
        self._finishing = False
        self.first_run = False
        self.ready = False          # ボタンが作られるまで highlight_next を無視する
        self.apply_theme(app.themes.current)
        self._build()
        app.i18n.language_changed.connect(lambda _c: self._schedule_rebuild())

    # ---- 構築 ----
    def _build(self) -> None:
        self.ready = False
        if self._content is not None:
            self._content.setParent(None)
            self._content.deleteLater()
        t = self.app.i18n.t
        self.setWindowTitle(t("hello.title"))
        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(36, 24, 36, 22); lay.setSpacing(14)
        self.dots = ProgressDots([t("hello.step." + k) for k in STEP_KEYS], self.index)
        lay.addWidget(self.dots)
        self.stack = QStackedWidget()
        self.steps = []
        for cls in STEP_CLASSES:
            s = cls(self.app, self)
            self.steps.append(s)
            self.stack.addWidget(s)
        lay.addWidget(self.stack, 1)
        bar = QWidget(); h = QHBoxLayout(bar); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8)
        self.skip_btn = QPushButton(t("hello.skip"))
        self.back_btn = QPushButton(t("hello.back"))
        self.next_btn = QPushButton(t("hello.next")); self.next_btn.setProperty("role", "accent")
        self.skip_btn.clicked.connect(lambda: self.finish(skipped=True))
        self.back_btn.clicked.connect(self.back)
        self.next_btn.clicked.connect(self.next)
        h.addWidget(self.skip_btn); h.addStretch(1); h.addWidget(self.back_btn); h.addWidget(self.next_btn)
        lay.addWidget(bar)
        outer = self.layout() or QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)
        self._content = root
        self.ready = True
        self.go(self.index, rebuilt=True)

    def _schedule_rebuild(self) -> None:
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._rebuild)

    def _rebuild(self) -> None:
        self._pending = False
        if self.practice is not None:
            self.practice.retranslate()
        # 課題の達成状態はコーディネータが持つので、言語・テーマの切替で消えない
        self._build()

    def apply_theme(self, theme=None) -> None:
        super().apply_theme(theme)
        if self._content is not None:
            self._schedule_rebuild()

    # ---- 移動 ----
    def go(self, i: int, rebuilt: bool = False) -> None:
        i = max(0, min(N_STEPS - 1, i))
        if not rebuilt and hasattr(self, "steps"):
            self.steps[self.index].on_leave()
        self.index = i
        self.stack.setCurrentIndex(i)
        self.dots.index = i
        self.dots.update()
        t = self.app.i18n.t
        self.back_btn.setVisible(i > 0)
        self.skip_btn.setVisible(i < N_STEPS - 1)
        last = i == N_STEPS - 1
        self.next_btn.setText(t("hello.finish") if last else t("hello.next"))
        self.highlight_next(False)
        self.coord.active = STEP_KEYS[i] == "try"
        self.steps[i].on_enter(rebuilt)

    def next(self) -> None:
        if self.index >= N_STEPS - 1:
            self.finish()
        else:
            self.go(self.index + 1)

    def back(self) -> None:
        self.go(self.index - 1)

    def highlight_next(self, on: bool) -> None:
        """課題が全部済んだら「次へ」を目立たせる（アクセント色の枠）。"""
        if not self.ready:
            return
        c = style.colors()
        self.next_btn.setStyleSheet(f"QPushButton {{ border: 2px solid {c['text']}; }}" if on else "")

    # ---- 練習窓 ----
    def open_practice(self) -> None:
        if self.practice is None:
            self.practice = PracticeWindow(self.app)
            self.coord.window = self.practice
        self.coord.active = True
        self.practice.place_near(self)
        self.practice.show()
        self.practice.raise_()
        self.practice.activateWindow()

    def close_practice(self) -> None:
        self.coord.active = False
        if self.practice is not None:
            self.practice.hide()

    # ---- 終了 ----
    def finish(self, skipped: bool = False) -> None:
        """完了/スキップ/× のどれでも hello_done を立てて閉じる。スキップ時は再表示の場所を知らせる。"""
        if self._finishing:
            return
        self._finishing = True
        try:
            self.app.config.set("general.hello_done", True)
            self.close_practice()
            self.hide()
            if skipped:
                self.app._toast("hello.reshow_notice", None)
            if self.first_run:
                self.first_run = False
                QTimer.singleShot(0, self.app.show_settings)      # 初回は終わったら設定画面へ（§20.7）
        finally:
            self._finishing = False

    def restart(self) -> None:
        """もう一度見る: 最初のステップから。"""
        self.coord.reset()
        self.index = 0
        self._build()
        self.show_and_raise()

    def closeEvent(self, e) -> None:        # noqa: N802
        e.ignore()
        self.finish(skipped=True)

    def hideEvent(self, e) -> None:         # noqa: N802
        if self.practice is not None and not self._finishing and not e.spontaneous():
            self.practice.hide()
        super().hideEvent(e)
