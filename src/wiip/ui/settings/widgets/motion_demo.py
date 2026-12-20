"""動きのデモ: 小さな画面の中で、キーを押すとウィンドウがどう動くかを繰り返し見せる（表示中だけ動く）。"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ....core import demo
from ....core.actions import Kind
from ....core.geometry import Rect
from ... import style

_GLYPH = {Kind.MINIMIZE: "—", Kind.CLOSE: "×", Kind.MINIMIZE_OTHERS: "▭", Kind.FOCUS_DIR: "◎",
          Kind.STASH: "⇥", Kind.UNSTASH: "⇤", Kind.UNSTASH_ALL: "⇤", Kind.UNDO: "↶",
          Kind.INITIAL_FRAME: "↺", Kind.SCREEN_NEXT: "⇄", Kind.SCREEN_PREV: "⇄", Kind.SCREEN_DIR: "⇄"}
_EASE = QEasingCurve(QEasingCurve.OutCubic)


def os_animations_enabled() -> bool:
    try:
        from ....platform import registry
        return registry.client_area_animation()
    except Exception:       # noqa: BLE001  Windows 以外・読めない環境では動かす
        return True


class MotionDemo(QWidget):
    TICK = 33

    def __init__(self, app, width: int = 120, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self.setFixedSize(QSize(width, round(width * 0.625)))
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.action_id = ""
        self.frames: list[Rect] | None = None
        self.glyph = ""
        self._t = 0.0
        self.animated = True
        self._timer = QTimer(self)
        self._timer.setInterval(self.TICK)
        self._timer.timeout.connect(self._tick)
        self._vis = QTimer(self)                 # スクロールで見えなくなったら止める
        self._vis.setInterval(500)
        self._vis.timeout.connect(self._check_visible)
        app.config.changed.connect(self._on_config)

    _WATCH = ("animation.", "layout.", "features.window_ops.")

    def _on_config(self, path: str) -> None:
        """動きを減らす設定・余白・移動量が変わったら作り直す（作った後の変更にも追従する）。"""
        if self.action_id and (path == "" or path.startswith(self._WATCH)):
            self.set_action(self.action_id)

    # ---- 設定 ----
    def set_action(self, action_id: str) -> None:
        a = self.app
        self.action_id = action_id
        cfg, reg = a.config, a.engine.registry
        self.frames = demo.demo_frames(
            action_id, reg, None, outer_padding=cfg.get("layout.outer_padding"),
            inner_padding=cfg.get("layout.inner_padding"), almost_ratio=cfg.get("layout.almost_maximize_ratio"),
            move_step=cfg.get("features.window_ops.move_step"), resize_step=cfg.get("features.window_ops.resize_step"))
        act = reg.get(action_id)
        self.glyph = "" if self.frames else _GLYPH.get(act.kind if act else None, "•")
        self.animated = bool(cfg.get("animation.overlay")) and os_animations_enabled()
        self._t = 0.0
        self.setAccessibleName(action_id)
        self._sync_timer()
        self.update()

    # ---- 表示中だけ動かす ----
    def _sync_timer(self) -> None:
        run = bool(self.frames) and self.animated and self.isVisible()
        if run and not self._timer.isActive():
            self._timer.start(); self._vis.start()
        elif not run:
            self._timer.stop(); self._vis.stop()

    def showEvent(self, e) -> None:          # noqa: N802
        super().showEvent(e)
        self._sync_timer()

    def hideEvent(self, e) -> None:          # noqa: N802
        self._timer.stop(); self._vis.stop()
        super().hideEvent(e)

    def _check_visible(self) -> None:
        if self.visibleRegion().isEmpty():
            self._timer.stop()
        elif not self._timer.isActive():
            self._timer.start()

    def _tick(self) -> None:
        self._t += self.TICK
        self.update()

    # ---- 描画 ----
    def current_rect(self) -> Rect:
        """いま描くウィンドウの位置（仮想画面の座標）。アニメーションが無効なら終点。"""
        start = demo.default_start()
        if not self.frames:
            return start
        if not self.animated:
            return self.frames[-1]
        a, b, p = demo.at(len(self.frames), self._t)
        ra = start if a < 0 else self.frames[a]
        rb = start if b < 0 else self.frames[b]
        k = _EASE.valueForProgress(p) if a != b else 0.0
        return Rect(*(round(x + (y - x) * k) for x, y in zip(ra, rb)))

    def paintEvent(self, _e) -> None:        # noqa: N802
        c = style.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        scr = QRectF(0.5, 0.5, w - 1, h - 1)
        p.setPen(QPen(style.parse_color(c["sep_strong"]), 1)); p.setBrush(style.parse_color(c["fill"]))
        p.drawRoundedRect(scr, 4, 4)
        sx, sy = (w - 6) / demo.SCREEN.w, (h - 6) / demo.SCREEN.h
        r = self.current_rect()
        win = QRectF(3 + r.x * sx, 3 + r.y * sy, r.w * sx, r.h * sy)
        fill = style.parse_color(c["accent"]); fill.setAlpha(110)
        p.setPen(QPen(style.parse_color(c["accent"]), 1.2)); p.setBrush(fill)
        p.drawRoundedRect(win, 3, 3)
        if self.glyph:
            f = self.font(); f.setPixelSize(max(12, h // 2)); p.setFont(f)
            p.setPen(style.parse_color(c["text"]))
            p.drawText(scr, Qt.AlignCenter, self.glyph)
