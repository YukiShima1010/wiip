"""AnimatedThemePreview: 本物のラジアル/プレビュー枠/トーストのオーバーレイ（仮想表示）で、テーマの動きを見せる。

上段: デスクトップの場面（合成壁紙・窓 2 枚・カーソル）。下段: 設定画面の見本。
時間割は timeline.state（純粋関数）。状態が変わった瞬間だけオーバーレイのメソッドを呼び、補間はオーバーレイ自身に任せる。
"""
from __future__ import annotations

import copy
import logging
import time

import shiboken6
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QToolButton, QWidget

from ...core.direction import Direction
from ...theme.model import Theme, clean_theme
from ..glass.snapshot import GlassSnapshot
from ..overlay.preview import PreviewOverlay
from ..overlay.radial import RadialOverlay
from ..overlay.toast import ToastOverlay
from ..settings.widgets.theme_preview import paint_backdrop, paint_fake_window, render_widget
from . import timeline as TL
from .settings_mock import MOCK_H, MOCK_W, paint_settings_mock
from .. import style as ui_style

log = logging.getLogger("wiip.theme_preview")
GAP = 14                    # 場面と設定画面の見本の間（論理 px）
_WALL: QImage | None = None
_BACKDROP: QImage | None = None


def scene_wallpaper() -> QImage:
    """場面の壁紙（窓 B は固定。窓 A は動くので含めない）。"""
    global _WALL
    if _WALL is None:
        img = QImage(TL.SCENE_W, TL.SCENE_H, QImage.Format_RGB32)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        paint_backdrop(p, TL.SCENE_W, TL.SCENE_H)
        paint_fake_window(p, QRectF(36, 36, 330, 200), "#202531")
        p.end()
        _WALL = img
    return _WALL


def mock_backdrop() -> QImage:
    """設定画面の見本の下に敷く、ぼけた壁紙（Acrylic の代わり）。"""
    global _BACKDROP
    if _BACKDROP is None:
        _BACKDROP = scene_wallpaper().scaled(24, 6, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return _BACKDROP


def _qrect(r: TL.Rect4) -> QRect:
    return QRect(round(r[0]), round(r[1]), round(r[2]), round(r[3]))


class AnimatedThemePreview(QWidget):
    def __init__(self, i18n=None, show_settings: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.show_settings = show_settings
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(300, 190 if not show_settings else 330)
        self.snap = GlassSnapshot()
        self.snap.set_source(scene_wallpaper(), QRect(0, 0, TL.SCENE_W, TL.SCENE_H), 1.0)
        self.radial, self.preview, self.toast = RadialOverlay(), PreviewOverlay(), ToastOverlay()
        self.destroyed.connect(lambda *_a, ov=(self.radial, self.preview, self.toast): [o.deleteLater() for o in ov if shiboken6.isValid(o)])
        self.overlays = (self.preview, self.radial, self.toast)       # 描く順
        for o in self.overlays:
            o.virtual = True
            o.style_backend = "snapshot"
            o.set_snapshot(self.snap)
        self._theme: Theme | None = None
        self._labels: dict[Direction, str] = {}
        self._toast_text = ""
        self._animate, self._speed = True, 1.0
        self.note = ""
        self.paused = False
        self._hover = False
        self._manual = (0.0, 0.0)
        self._t = 0.0
        self._last = time.monotonic()
        self._state: TL.SceneState | None = None
        self._prev: TL.SceneState | None = None
        self.last_frame_ms = 0.0
        self._slow = 0
        self._dirty = 30            # 一時停止中でも、変更の直後はこの回数だけ描き直す
        self.frame_interval = 33
        self._timer = QTimer(self)
        self._timer.setInterval(self.frame_interval)
        self._timer.timeout.connect(self._tick)
        self.btn = QToolButton(self)
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setText("⏸")
        self.btn.setFixedSize(30, 26)
        self.btn.clicked.connect(lambda: self.set_paused(not self.paused))
        if i18n is not None:
            self.set_labels(i18n)

    # ---- 設定 ----
    def set_labels(self, i18n) -> None:
        """ラジアル中央の文字とトーストの文言（現在の言語）。"""
        self._labels = {d: i18n.t("action." + aid) for d, aid in TL.DIR_ACTION.items()}
        self._toast_text = self._labels[TL.FINAL_DIRECTION]
        self.btn.setToolTip(i18n.t("theme_preview.pause"))

    def set_motion(self, animate: bool, speed: float, note: str = "") -> None:
        """アニメーション設定（animation.overlay / animation.speed）。OFF のときも、テーマの動きの形は見せる。"""
        self._animate, self._speed, self.note = animate, max(0.1, speed), note
        self.radial.configure(8, True, self._speed)
        self.preview.animate, self.preview.speed = True, self._speed
        self.update()

    def set_theme(self, theme: Theme | dict) -> None:
        data = theme.data if isinstance(theme, Theme) else theme
        data, _ = clean_theme(copy.deepcopy(data))
        self._theme = Theme(data)
        g = data["glass"]
        self.snap.update_blur(g["blur_radius"], g["saturation"])
        for o in self.overlays:
            o.set_theme(self._theme)
        if self.radial.is_shown():            # 半径が変わっても中心を保つ
            s = self.radial.size_for_theme()
            self.radial.resize(s, s)
            self.radial.move(round(TL.CENTER[0]) - s // 2, round(TL.CENTER[1]) - s // 2)
        self._dirty = 30
        if self._prev is not None and self._prev.preview is not None and self.preview.is_shown():
            self.preview.show_rect(_qrect(self._prev.preview))
        self.update()

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        self._dirty = 30
        self.btn.setText("▶" if paused else "⏸")
        self._last = time.monotonic()

    # ---- 時間 ----
    def advance(self, dt: float) -> TL.SceneState:
        """dt 秒進めて状態を反映する（テストからも使う）。"""
        if not (self.paused or self._hover):
            self._t = (self._t + dt) % TL.PERIOD
        return self.apply_state(self._compute())

    def _compute(self) -> TL.SceneState:
        if self._hover:
            return TL.manual_state(*self._manual)
        m = self._theme["motion"] if self._theme is not None else {"duration_ms": 180, "easing": "out-cubic"}
        return TL.state(self._t, m["duration_ms"], m["easing"], self._speed)

    def _tick(self) -> None:
        if not self.isVisible() or self.window().isMinimized():
            return
        if self.paused and not self._hover:
            if self._dirty <= 0:
                return
            self._dirty -= 1
        now = time.monotonic()
        dt = min(0.1, now - self._last)
        self._last = now
        self.advance(dt)
        self.update()

    def apply_state(self, s: TL.SceneState) -> TL.SceneState:
        """状態が変わった瞬間だけ、オーバーレイのメソッドを呼ぶ。"""
        prev, self._prev, self._state = self._prev, s, s
        if self._theme is None:
            return s
        was_r = prev.radial_visible if prev else False
        if s.radial_visible and not was_r:
            c = TL.CENTER
            self.radial.show_at(QPoint(round(c[0]), round(c[1])))
        elif not s.radial_visible and was_r:
            self.radial.hide()
        if s.radial_visible and (not was_r or prev is None or s.active != prev.active):
            self.radial.set_active(s.active, self._labels.get(s.active, "") if s.active else "")
        if s.preview is not None:
            if prev is None or prev.preview != s.preview:
                self.preview.show_rect(_qrect(s.preview))
        elif prev is None or prev.preview is not None:
            self.preview.hide_preview()
        if s.toast and not (prev and prev.toast):
            self.toast.show_message(self._toast_text, QRect(0, 0, TL.SCENE_W, TL.SCENE_H), 60000)
        elif not s.toast and (prev is None or prev.toast):
            self.toast.hide()
        return s

    # ---- 表示 ----
    def showEvent(self, e) -> None:         # noqa: N802
        super().showEvent(e)
        self._last = time.monotonic()
        self._timer.start()

    def hideEvent(self, e) -> None:         # noqa: N802
        super().hideEvent(e)
        self._timer.stop()

    def _layout(self) -> tuple[float, QRectF, QRectF | None]:
        total_h = TL.SCENE_H + ((GAP + MOCK_H) if self.show_settings else 0)
        k = min(self.width() / TL.SCENE_W, self.height() / total_h)
        ox, oy = (self.width() - TL.SCENE_W * k) / 2, (self.height() - total_h * k) / 2
        scene = QRectF(ox, oy, TL.SCENE_W * k, TL.SCENE_H * k)
        mock = QRectF(ox, oy + (TL.SCENE_H + GAP) * k, MOCK_W * k, MOCK_H * k) if self.show_settings else None
        return k, scene, mock

    def resizeEvent(self, e) -> None:       # noqa: N802
        super().resizeEvent(e)
        _k, scene, _m = self._layout()
        self.btn.move(int(scene.right()) - self.btn.width() - 8, int(scene.top()) + 8)

    def mouseMoveEvent(self, e) -> None:    # noqa: N802
        k, scene, _m = self._layout()
        pos = e.position()
        x, y = (pos.x() - scene.left()) / k, (pos.y() - scene.top()) / k
        inside = 0 <= x <= TL.SCENE_W and 0 <= y <= TL.SCENE_H
        was = self._hover
        self._hover = inside
        if inside:
            self._manual = (x - TL.CENTER[0], y - TL.CENTER[1])
        if inside or was:
            self.apply_state(self._compute())
            self.update()

    def leaveEvent(self, e) -> None:        # noqa: N802
        super().leaveEvent(e)
        if self._hover:
            self._hover = False
            self._last = time.monotonic()
            self.apply_state(self._compute())
            self.update()

    def _draw_scene(self, dpr: float, scale: float) -> QPixmap:
        s = self._state
        eff = max(0.4, dpr * scale)
        pm = QPixmap(max(1, round(TL.SCENE_W * eff)), max(1, round(TL.SCENE_H * eff)))
        pm.setDevicePixelRatio(eff)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRect(0, 0, TL.SCENE_W, TL.SCENE_H), scene_wallpaper())
        if s is not None:
            self._paint_window_a(p, QRectF(*s.window_a))
        if self._theme is not None:
            for o in self.overlays:
                if o.is_shown():
                    p.drawPixmap(o.pos(), render_widget(o, eff))
        if s is not None and (s.cursor_visible or self._hover):
            self._paint_cursor(p, QPointF(*(self._cursor_pos() if self._hover else s.cursor)))
        if self.note:
            self._paint_note(p)
        p.end()
        return pm

    def _cursor_pos(self) -> tuple[float, float]:
        return TL.CENTER[0] + self._manual[0], TL.CENTER[1] + self._manual[1]

    @staticmethod
    def _paint_window_a(p: QPainter, r: QRectF) -> None:
        path = QPainterPath(); path.addRoundedRect(r, 10, 10)
        for i in range(6, 0, -1):          # やわらかい影
            p.fillPath(path.translated(0, 6), QColor(0, 0, 0, 5 + i))
            sh = QPainterPath(); sh.addRoundedRect(r.adjusted(-i, -i, i, i + 4), 10 + i, 10 + i)
            p.fillPath(sh, QColor(0, 0, 0, 7))
        paint_fake_window(p, r, "#F4F6FA")
        p.setPen(QPen(QColor(0, 0, 0, 40), 1)); p.setBrush(Qt.NoBrush); p.drawPath(path)

    @staticmethod
    def _paint_cursor(p: QPainter, at: QPointF) -> None:
        poly = QPolygonF([QPointF(0, 0), QPointF(0, 17), QPointF(4.2, 13.2), QPointF(7.2, 19.8), QPointF(9.6, 18.8),
                          QPointF(6.7, 12.4), QPointF(12, 12.4)])
        p.save(); p.translate(at)
        p.setPen(QPen(QColor(0, 0, 0, 230), 1.4)); p.setBrush(QColor("#FFFFFF")); p.drawPolygon(poly)
        p.restore()

    def _paint_note(self, p: QPainter) -> None:
        f = ui_style.ui_font(11)
        p.setFont(f)
        w = p.fontMetrics().horizontalAdvance(self.note) + 16
        r = QRectF(10, 10, w, 22)
        path = QPainterPath(); path.addRoundedRect(r, 11, 11)
        p.fillPath(path, QColor(0, 0, 0, 150))
        p.setPen(QColor("#FFFFFF")); p.drawText(r, Qt.AlignCenter, self.note)

    def paintEvent(self, _e) -> None:       # noqa: N802
        t0 = time.perf_counter()
        k, scene, mock = self._layout()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        if self._theme is not None:
            if self._state is None:
                self.apply_state(self._compute())
            pm = self._draw_scene(self.devicePixelRatioF(), k)
            clip = QPainterPath(); clip.addRoundedRect(scene, 12, 12)
            p.setClipPath(clip)
            p.drawPixmap(scene, pm, QRectF(pm.rect()))
            p.setClipping(False)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1)); p.setBrush(Qt.NoBrush); p.drawPath(clip)
            if mock is not None:
                paint_settings_mock(p, mock, self._theme, TL.toggle_at(self._t), mock_backdrop())
        p.end()
        self.last_frame_ms = (time.perf_counter() - t0) * 1000.0
        self._adapt()

    def _adapt(self) -> None:
        """1 フレームが重いときは 20fps に落とす（軽く戻ったら戻す）。"""
        if self.last_frame_ms > 12.0:
            self._slow = min(30, self._slow + 1)
        else:
            self._slow = max(0, self._slow - 1)
        want = 50 if self._slow >= 10 else 33
        if want != self.frame_interval:
            self.frame_interval = want
            self._timer.setInterval(want)
            log.debug("preview frame %.1f ms -> interval %d ms", self.last_frame_ms, want)
