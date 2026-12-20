"""ハローの体験: 練習用の窓と、課題の達成判定。

練習窓は自分のプロセスの通常ウィンドウだが、`windows.allow_own_window` の許可リストに入れることで、
トリガー・ショートカットの配置対象になる（スタッシュ・ドラッグスナップ・一覧の対象には入らない）。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from PySide6.QtCore import QObject, QPoint, QTimer, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ...core.actions import Kind
from ...core.shortcuts import active_rows, practice_row
from ...platform import windows
from ..settings.widgets.basics import PlainLabel

log = logging.getLogger("wiip.hello")
PLACE_KINDS = {Kind.GRID, Kind.MAXIMIZE, Kind.ALMOST_MAXIMIZE, Kind.CENTER, Kind.CUSTOM, Kind.CYCLE,
               Kind.INITIAL_FRAME, Kind.UNDO}


class PracticeWindow(QWidget):
    """枠付きの通常ウィンドウ（520×340）。表示中だけ許可リストに入る。"""

    def __init__(self, app) -> None:
        super().__init__(None)
        self.app = app
        self.setWindowTitle(app.i18n.t("hello.try.practice_title"))
        self.setWindowIcon(app.qapp.windowIcon())
        self.resize(520, 340)
        self.setMinimumSize(280, 180)
        self.setObjectName("practice")
        self.setStyleSheet("QWidget#practice { background: #F4F6FA; } QLabel { color: #1B2230; background: transparent; }")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 24)
        self.msg = PlainLabel(app.i18n.t("hello.try.practice_msg"))
        self.msg.setAlignment(Qt.AlignCenter)
        self.msg.setStyleSheet("font-size: 26px; font-weight: 600; color: #1B2230;")
        self.msg.setWordWrap(True)
        self.hint = PlainLabel("")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("font-size: 14px; color: #5A6275;")
        lay.addStretch(1); lay.addWidget(self.msg); lay.addWidget(self.hint); lay.addStretch(1)
        self._allowed_hwnd = 0
        self._flash = QTimer(self)
        self._flash.setInterval(160)
        self._flash.timeout.connect(self._flash_tick)
        self._flash_n = 0
        box = self._hwnd_box = [0]          # 破棄時（仮想関数が呼べない）にも許可リストから外す
        self.destroyed.connect(lambda *_: box[0] and windows.allow_own_window(box[0], False))

    def retranslate(self) -> None:
        t = self.app.i18n.t
        self.setWindowTitle(t("hello.try.practice_title"))
        self.msg.setText(t("hello.try.practice_msg"))

    def place_near(self, anchor: QWidget) -> None:
        """アンカー（ハロー窓）の右隣へ。画面に収まらなければ画面中央。"""
        scr = anchor.screen() or QGuiApplication.primaryScreen()
        area = scr.availableGeometry()
        g = anchor.frameGeometry()
        x = g.right() + 16
        if x + self.width() > area.right():
            x = area.center().x() - self.width() // 2
        y = max(area.top() + 16, min(g.top() + 40, area.bottom() - self.height() - 16))
        self.move(QPoint(x, y))

    # ---- 許可リスト（表示中だけ。閉じる・破棄で必ず解除） ----
    def _register(self, on: bool) -> None:
        try:
            hwnd = int(self.winId()) if on else self._allowed_hwnd
        except RuntimeError:
            return
        if on:
            self._allowed_hwnd = self._hwnd_box[0] = hwnd
            windows.allow_own_window(hwnd, True)
        elif hwnd:
            windows.allow_own_window(hwnd, False)
            self._allowed_hwnd = self._hwnd_box[0] = 0

    def showEvent(self, e) -> None:        # noqa: N802
        super().showEvent(e)
        self._register(True)

    def hideEvent(self, e) -> None:        # noqa: N802
        self._register(False)
        super().hideEvent(e)

    def closeEvent(self, e) -> None:       # noqa: N802
        self._register(False)
        super().closeEvent(e)

    def hwnd(self) -> int:
        return self._allowed_hwnd

    # ---- ヒントの点滅 ----
    def flash_hint(self, text: str) -> None:
        self.hint.setText(text)
        self._flash_n = 0
        self._flash.start()

    def _flash_tick(self) -> None:
        self._flash_n += 1
        on = self._flash_n % 2 == 1
        self.hint.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {'#D6336C' if on else '#5A6275'};")
        if self._flash_n >= 6:
            self._flash.stop()
            self.hint.setStyleSheet("font-size: 14px; color: #5A6275;")


@dataclass
class Task:
    id: str                    # "menu" | "place" | "keys"
    done: bool = False
    auto: bool = False         # 自動で達成扱い（機能が OFF など）
    note: str = ""


class PracticeCoordinator(QObject):
    """シグナルを聞いて課題を判定する。ウィジェットを持たない（ステップの作り直しに影響されない）。"""
    changed = Signal()
    need_click = Signal()          # 練習窓以外が前面のままトリガーを押した

    def __init__(self, app) -> None:
        super().__init__(app)
        self.app = app
        self.window: PracticeWindow | None = None
        self.active = False
        self.tasks: list[Task] = []
        self.key_row = None
        self.reset()
        app.trigger.menu_shown.connect(self._on_menu)
        app.engine.executed.connect(self._on_executed)
        app.router.trigger_down.connect(self._on_trigger_down)

    # ---- 課題 ----
    def reset(self) -> None:
        cfg = self.app.config
        rows = active_rows(cfg.data, self.app.engine.registry)
        self.key_row = practice_row(rows)
        radial_on = bool(cfg.get("features.radial_menu.enabled"))
        self.tasks = [Task("menu", auto=not radial_on, done=not radial_on),
                      Task("place", auto=False, done=False)]
        if self.key_row is not None:
            self.tasks.append(Task("keys"))
        self.changed.emit()

    def all_done(self) -> bool:
        return all(t.done for t in self.tasks)

    def _mark(self, tid: str) -> None:
        for t in self.tasks:
            if t.id == tid and not t.done:
                t.done = True
                self.changed.emit()

    def _is_practice(self, hwnd: int) -> bool:
        return self.window is not None and hwnd != 0 and hwnd == self.window.hwnd()

    # ---- シグナル ----
    def _on_menu(self, hwnd: int) -> None:
        if self.active and self._is_practice(hwnd):
            self._mark("menu")

    def _on_executed(self, action_id: str, hwnd: int) -> None:
        if not (self.active and self._is_practice(hwnd)):
            return
        act = self.app.engine.registry.get(action_id)
        if act is None or act.kind not in PLACE_KINDS:
            return
        via_key = self.app.trigger.consumed        # トリガー中のショートカット / グローバルショートカットで実行された
        if via_key:
            if self.key_row is not None and action_id == self.key_row.action_id:
                self._mark("keys")
        else:
            self._mark("place")

    def _on_trigger_down(self) -> None:
        """ハロー窓（自分の窓なので対象外）が前面のままトリガーを押したら、練習窓のクリックを促す。"""
        if not self.active or self.window is None or not self.window.isVisible():
            return
        fg = windows.foreground_window(own_pid=-1)
        if fg is not None and fg != self.window.hwnd():
            self.window.flash_hint(self.app.i18n.t("hello.try.hint_click"))
            self.need_click.emit()
