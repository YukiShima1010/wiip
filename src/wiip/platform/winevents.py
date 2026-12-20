"""SetWinEventHook の薄いラッパー。コールバックは呼び出しスレッド（Qt のメインスレッド）で届く。"""
from __future__ import annotations

import logging
from typing import Callable

from . import win32 as W

log = logging.getLogger("wiip.winevents")
Callback = Callable[[int, int, int, int], None]      # event, hwnd, id_object, id_child


class WinEventHub:
    def __init__(self) -> None:
        self._cbs: dict[int, Callback] = {}
        self._proc = W.WINEVENTPROC(self._on_event)      # 属性に保持して GC させない

    def _on_event(self, hook, event, hwnd, id_object, id_child, _thread, _time) -> None:
        cb = self._cbs.get(int(hook or 0))
        if cb is None:
            return
        try:
            cb(int(event), W.hwnd_of(hwnd), int(id_object), int(id_child))
        except Exception:
            log.exception("winevent callback failed")

    def subscribe(self, event_min: int, event_max: int, cb: Callback) -> int:
        """購読を開始し、解除用のハンドルを返す（失敗は 0）。"""
        h = W.user32.SetWinEventHook(event_min, event_max, None, self._proc, 0, 0,
                                     W.WINEVENT_OUTOFCONTEXT | W.WINEVENT_SKIPOWNPROCESS)
        h = int(h or 0)
        if h:
            self._cbs[h] = cb
        else:
            log.error("SetWinEventHook failed")
        return h

    def unsubscribe(self, handle: int) -> None:
        if handle and self._cbs.pop(handle, None) is not None:
            W.user32.UnhookWinEvent(handle)

    def stop(self) -> None:
        for h in list(self._cbs):
            self.unsubscribe(h)
