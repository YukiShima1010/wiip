"""トリガー押下〜確定の制御（ラジアル表示・プレビュー・確定実行）。"""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QPoint, QTimer, Signal
from PySide6.QtGui import QCursor, QGuiApplication

from ..core.direction import classify, slot_key
from ..i18n.labels import action_label
from ..platform import windows

log = logging.getLogger("wiip.trigger")


class TriggerController(QObject):
    menu_shown = Signal(int)        # ラジアルを出した対象の hwnd

    def __init__(self, config, engine, router, glass, radial, preview, i18n, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.config, self.engine, self.router, self.glass = config, engine, router, glass
        self.radial, self.preview, self.i18n = radial, preview, i18n
        self.hwnd: int | None = None
        self.origin: QPoint | None = None
        self.current_action: str | None = None
        self.consumed = False
        self.active = False
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._delay = QTimer(self)
        self._delay.setSingleShot(True)
        self._delay.timeout.connect(self._show_menu)
        router.trigger_down.connect(self.on_down)
        router.trigger_up.connect(self.on_up)
        router.action.connect(self.on_action)
        router.cancel.connect(self.on_cancel)

    # ---- helpers ----
    def _ui_on(self, key: str) -> bool:
        return bool(self.config.get(f"features.{key}.enabled"))

    def _action_for(self, d) -> str | None:
        rm = "features.radial_menu."
        if d is None:
            return self.config.get(rm + "center_action")
        return self.config.get(rm + "slots").get(slot_key(d))

    # ---- router handlers ----
    def on_down(self) -> None:
        log.debug("trigger down")
        self.active, self.consumed, self.current_action = True, False, None
        self.hwnd = windows.foreground_window()
        self.origin = QCursor.pos()
        if self.hwnd is not None and self.engine.target_error(self.hwnd):
            self.hwnd = None            # 操作できない対象。メニューは出さず、押下時にトーストを出す
            self._pending_error = True
        else:
            self._pending_error = False
        if self._ui_on("radial_menu") and self.hwnd is not None:
            delay = self.config.get("features.radial_menu.show_delay_ms")
            if delay > 0:
                self._delay.start(delay)
            else:
                self._show_menu()

    def _show_menu(self) -> None:
        if not self.active or self.hwnd is None:
            return
        scr = QGuiApplication.screenAt(self.origin) or QGuiApplication.primaryScreen()
        backend = self.glass.prepare(scr)
        for o in (self.radial, self.preview):
            o.set_snapshot(self.glass.snap); o.style_backend = backend
        a = self.config.get("animation.overlay"); sp = self.config.get("animation.speed")
        self.radial.configure(self.config.get("features.radial_menu.directions"), a, sp)
        self.preview.animate, self.preview.speed = a, sp
        self.radial.show_at(self.origin)
        self._timer.start()
        self.menu_shown.emit(self.hwnd)

    def _tick(self) -> None:
        if self.origin is None or self.consumed:
            return
        pos = QCursor.pos()
        rm = "features.radial_menu."
        d = classify(pos.x() - self.origin.x(), pos.y() - self.origin.y(),
                     self.config.get(rm + "dead_zone"), self.config.get(rm + "directions"))
        aid = self._action_for(d)
        label = action_label(self.i18n, self.config, aid) if aid and self.engine.registry.get(aid) else ""
        self.radial.set_active(d, label)
        if aid != self.current_action:
            self.current_action = aid
            self._update_preview(aid)

    def _update_preview(self, aid: str | None) -> None:
        if not self._ui_on("preview"):
            return
        plan = self.engine.preview(aid, self.hwnd)
        if plan is None or plan.rect is None:
            self.preview.hide_preview(); return
        sm = self.engine.screens
        mon = sm.by_id(plan.monitor_id) if plan.monitor_id is not None else sm.from_hwnd(self.hwnd)
        scr = sm.qscreen(mon)
        if self.glass.snap.logical != scr.geometry():
            b = self.glass.prepare(scr)
            self.preview.set_snapshot(self.glass.snap); self.preview.style_backend = b
        was = self.preview.isVisible()
        self.preview.show_rect(sm.to_logical_rect(plan.rect, mon))
        if not was:
            self.radial.raise_()

    def _hide_ui(self) -> None:
        self._timer.stop(); self._delay.stop()
        self.radial.hide(); self.preview.hide_preview()

    def on_action(self, aid: str) -> None:
        """トリガー中のショートカット / トリガー外のグローバルショートカット。"""
        log.debug("action %s (trigger active=%s hwnd=%s)", aid, self.active, self.hwnd)
        hwnd = self.hwnd if self.active else windows.foreground_window()
        self.consumed = True
        self._hide_ui()
        if self.active and hwnd is None:
            self.engine.message.emit("error.no_target", 0)
            return
        self.engine.run(aid, hwnd)

    def on_cancel(self) -> None:
        self.consumed = True
        self._hide_ui()

    def on_up(self, clean: bool) -> None:
        log.debug("trigger up clean=%s consumed=%s action=%s", clean, self.consumed, self.current_action)
        was_consumed, aid, hwnd = self.consumed, self.current_action, self.hwnd
        self.active = False
        self._hide_ui()
        if clean:
            self.router.apply_mask()
        if getattr(self, "_pending_error", False):
            fg = windows.foreground_window()
            self.engine.message.emit(self.engine.target_error(fg) or "error.no_target", 0)
        elif not was_consumed and aid and hwnd is not None:
            self.engine.run(aid, hwnd)
        self.hwnd = self.origin = None
