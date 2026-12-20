"""ドラッグスナップ: ウィンドウを画面の端・角へ引きずって離すと、割り当てた配置にする。"""
from __future__ import annotations

import logging

from PySide6.QtCore import QTimer

from ..core.geometry import Point
from ..core.snap_zones import zone_at
from ..platform import registry, windows
from ..platform import win32 as W
from .base import Feature

log = logging.getLogger("wiip.dragsnap")
SIZE_TOL = 2          # この px を超えてサイズが変われば「リサイズ操作」とみなす


class DragSnapFeature(Feature):
    key = "drag_snap"

    def __init__(self, config, engine, hub, glass, preview, parent=None) -> None:
        super().__init__(config, parent)
        self.engine, self.hub, self.glass, self.preview = engine, hub, glass, preview
        self.paused = False
        self._handle = 0
        self._hwnd: int | None = None
        self._start_size: tuple[int, int] | None = None
        self._resizing = False
        self._cancelled = False
        self._zone: str | None = None
        self._action: str | None = None
        self._shown_monitor: int | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._poll = QTimer(self)                  # OS のスナップ設定の変化を拾う
        self._poll.setInterval(3000)
        self._poll.timeout.connect(self._refresh_status)

    # ---- 開始・停止 ----
    def start(self) -> None:
        self._handle = self.hub.subscribe(W.EVENT_SYSTEM_MOVESIZESTART, W.EVENT_SYSTEM_MOVESIZEEND, self._on_event)
        if not self._handle:
            raise RuntimeError("SetWinEventHook failed")
        self._poll.start()
        self._refresh_status()

    def stop(self) -> None:
        self._poll.stop()
        self._end(commit=False)
        self.hub.unsubscribe(self._handle)
        self._handle = 0
        self.set_status("stopped")

    def _refresh_status(self) -> None:
        if registry.windows_snap_enabled():
            if self.status != "waiting":
                self.set_status("waiting", "status.snap_os_enabled")
        elif self.status != "running":
            self.set_status("running")

    # ---- イベント ----
    def _on_event(self, event: int, hwnd: int, id_object: int, _child: int) -> None:
        if id_object != W.OBJID_WINDOW or not hwnd:
            return
        if event == W.EVENT_SYSTEM_MOVESIZESTART:
            self._begin(hwnd)
        elif event == W.EVENT_SYSTEM_MOVESIZEEND and hwnd == self._hwnd:
            self._end(commit=True)

    def _excluded(self, hwnd: int) -> bool:
        ex = {e.lower() for e in self.config.get("features.drag_snap.excluded_apps")}
        return bool(ex) and windows.exe_name(hwnd).lower() in ex

    def _begin(self, hwnd: int) -> None:
        self._end(commit=False)
        if self.status != "running" or self.paused:
            return
        if self.engine.target_error(hwnd) is not None or self._excluded(hwnd):
            return
        frame = windows.frame_rect(hwnd)
        if frame is None:
            return
        self.engine.refresh_screens()
        self._hwnd, self._start_size = hwnd, (frame.w, frame.h)
        self._resizing = self._cancelled = False
        self._zone = self._action = None
        self._shown_monitor = None
        self._timer.start()

    def _tick(self) -> None:
        hwnd = self._hwnd
        if hwnd is None or not windows.is_valid(hwnd):
            self._end(commit=False)
            return
        if windows.key_down(W.VK_ESCAPE):
            self._cancelled = True
        frame = windows.frame_rect(hwnd)
        if frame is not None and self._start_size and not self._resizing:
            if abs(frame.w - self._start_size[0]) > SIZE_TOL or abs(frame.h - self._start_size[1]) > SIZE_TOL:
                if not windows.is_maximized(hwnd):
                    self._resizing = True
        if self._resizing or self._cancelled:
            self._set_zone(None, None, None)
            return
        p = windows.cursor_pos()
        cur = Point(p[0], p[1])
        sm = self.engine.screens
        mon = sm.from_point(cur)
        cfg = "features.drag_snap."
        zone = zone_at(cur, mon.info(), sm.infos(), round(self.config.get(cfg + "edge_px") * mon.scale),
                       round(self.config.get(cfg + "corner_px") * mon.scale))
        action = self.config.get(cfg + "zones").get(zone) if zone else None
        self._set_zone(zone, action, mon)

    def _set_zone(self, zone, action, mon) -> None:
        if (zone, action) == (self._zone, self._action) and (mon is None or mon.id == self._shown_monitor):
            return
        self._zone, self._action = zone, action
        if not action or not self.config.get("features.drag_snap.preview"):
            self.preview.hide_preview()
            self._shown_monitor = None
            return
        plan = self.engine.preview(action, self._hwnd)
        if plan is None or plan.rect is None:
            self.preview.hide_preview()
            return
        sm = self.engine.screens
        target_mon = sm.by_id(plan.monitor_id) if plan.monitor_id is not None else mon
        scr = sm.qscreen(target_mon)
        if self.glass.snap.logical != scr.geometry() or not self.preview.isVisible():
            backend = self.glass.prepare(scr)       # 非表示→表示 / 別モニタへ移った時だけ撮り直す
            self.preview.set_snapshot(self.glass.snap)
            self.preview.style_backend = backend
        self.preview.animate = self.config.get("animation.overlay")
        self.preview.speed = self.config.get("animation.speed")
        self.preview.show_rect(sm.to_logical_rect(plan.rect, target_mon))
        self._shown_monitor = mon.id if mon else None

    def _end(self, commit: bool) -> None:
        if self._hwnd is None:
            return
        self._timer.stop()
        hwnd, action = self._hwnd, self._action
        ok = commit and action and not self._resizing and not self._cancelled
        self._hwnd = self._start_size = None
        self._zone = self._action = None
        self.preview.hide_preview()
        if ok:
            log.debug("drag snap %s -> %s", hwnd, action)
            QTimer.singleShot(30, lambda: self.engine.run(action, hwnd))     # OS のドラッグ終了処理の後に
