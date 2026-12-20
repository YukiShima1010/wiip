"""モニタ列挙と物理⇔論理座標変換（座標変換はここだけ）。"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass

from ..core.geometry import MonitorInfo, Point, Rect
from . import win32 as W


@dataclass(frozen=True)
class Monitor:
    id: int
    hmonitor: int
    device: str
    rect: Rect
    work: Rect
    scale: float
    primary: bool

    def info(self) -> MonitorInfo:
        return MonitorInfo(self.id, self.rect, self.work, self.scale, self.primary)


def _rect(r) -> Rect:
    return Rect(r.left, r.top, r.right - r.left, r.bottom - r.top)


def _scale(hmon) -> float:
    dx, dy = W.w.UINT(), W.w.UINT()
    if W.shcore.GetDpiForMonitor(hmon, W.MDT_EFFECTIVE_DPI, ctypes.byref(dx), ctypes.byref(dy)) == 0 and dx.value:
        return dx.value / 96.0
    return 1.0


class ScreenMap:
    def __init__(self, monitors: list[Monitor]) -> None:
        self._m = sorted(monitors, key=lambda m: (m.rect.x, m.rect.y))
        self._m = [Monitor(i, m.hmonitor, m.device, m.rect, m.work, m.scale, m.primary) for i, m in enumerate(self._m)]

    @classmethod
    def snapshot(cls) -> "ScreenMap":
        found: list[Monitor] = []

        def cb(hmon, _hdc, _rc, _lp):
            mi = W.MONITORINFOEXW(cbSize=ctypes.sizeof(W.MONITORINFOEXW))
            if W.user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                found.append(Monitor(0, int(hmon), mi.szDevice, _rect(mi.rcMonitor), _rect(mi.rcWork),
                                     _scale(hmon), bool(mi.dwFlags & 1)))
            return True

        proc = W.MONITORENUMPROC(cb)
        W.user32.EnumDisplayMonitors(None, None, proc, 0)
        return cls(found)

    def monitors(self) -> list[Monitor]:
        return list(self._m)

    def infos(self) -> tuple[MonitorInfo, ...]:
        return tuple(m.info() for m in self._m)

    def from_hwnd(self, hwnd: int) -> Monitor:
        h = W.user32.MonitorFromWindow(hwnd, W.MONITOR_DEFAULTTONEAREST)
        return next((m for m in self._m if m.hmonitor == int(h or 0)), self._m[0])

    def from_point(self, p: Point) -> Monitor:
        h = W.user32.MonitorFromPoint(W.POINT(p.x, p.y), W.MONITOR_DEFAULTTONEAREST)
        return next((m for m in self._m if m.hmonitor == int(h or 0)), self._m[0])

    def by_id(self, i: int) -> Monitor | None:
        return next((m for m in self._m if m.id == i), None)

    # ---- Qt との変換（Qt は遅延 import）----
    def _qscreen(self, m: Monitor):
        from PySide6.QtGui import QGuiApplication
        for s in QGuiApplication.screens():
            if s.name() == m.device:
                return s
        return QGuiApplication.primaryScreen()

    def qscreen(self, m: Monitor):
        return self._qscreen(m)

    def to_logical_rect(self, r: Rect, m: Monitor):
        from PySide6.QtCore import QRect
        g = self._qscreen(m).geometry()
        s = m.scale
        return QRect(round(g.x() + (r.x - m.rect.x) / s), round(g.y() + (r.y - m.rect.y) / s),
                     max(1, round(r.w / s)), max(1, round(r.h / s)))

    def to_physical_point(self, x: int, y: int) -> Point:
        """Qt 論理座標 → 物理。"""
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtCore import QPoint
        scr = QGuiApplication.screenAt(QPoint(x, y)) or QGuiApplication.primaryScreen()
        m = next((m for m in self._m if m.device == scr.name()), self._m[0])
        g = scr.geometry()
        return Point(round(m.rect.x + (x - g.x()) * m.scale), round(m.rect.y + (y - g.y()) * m.scale))

    def monitor_of_qpoint(self, x: int, y: int) -> Monitor:
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtCore import QPoint
        scr = QGuiApplication.screenAt(QPoint(x, y)) or QGuiApplication.primaryScreen()
        return next((m for m in self._m if m.device == scr.name()), self._m[0])
