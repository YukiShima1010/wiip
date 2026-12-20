"""KeyRouter: フックスレッド → Qt シグナル。"""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QTimer, Signal

from ..platform import inject
from ..platform.hooks import KeyboardHookThread, async_down
from .router_core import RouterCore, RouterTable

log = logging.getLogger("wiip.router")


class KeyRouter(QObject):
    trigger_down = Signal()
    trigger_up = Signal(bool)        # 引数: 「トリガー中に他キーが通らなかった」= メニューマスクが必要
    action = Signal(str)
    cancel = Signal()
    captured = Signal(list)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.core = RouterCore(self._emit)
        self._hook = KeyboardHookThread(self._on_hook)
        self._mismatch_ms = 0
        self._watch = QTimer(self)
        self._watch.setInterval(250)
        self._watch.timeout.connect(self._check)

    def _emit(self, name: str, *args) -> None:       # フックスレッドから呼ばれる。Signal.emit は別スレッド安全
        getattr(self, name).emit(*args)

    def _on_hook(self, vk: int, down: bool, injected: bool) -> bool:
        return self.core.on_key(vk, down)

    def start(self) -> bool:
        ok = self._hook.start_and_wait()
        self._watch.start()
        return ok

    def stop(self) -> None:
        self._watch.stop()
        self._hook.stop()

    def set_table(self, t: RouterTable) -> None:
        self.core.set_table(t)

    def set_paused(self, p: bool) -> None:
        self.core.paused = p
        if p:
            self.core.reset()

    def set_capture(self, on: bool) -> None:
        self.core.capture = on
        self.core.down.clear()

    def apply_mask(self) -> None:
        inject.mask_menu_keys()

    def _check(self) -> None:
        """フック喪失・押下状態の取りこぼしを検出して復旧する。"""
        for e in list(self._hook.errors):
            log.error("hook callback error: %s", e)
        self._hook.errors.clear()
        c = self.core
        trig = c.table.trigger
        if not trig.groups or c.capture:
            return
        real = all(any(async_down(v) for v in g) for g in trig.groups)
        if real and not c.active and not c.paused:
            self._mismatch_ms += 250
            if self._mismatch_ms >= 500:
                log.warning("trigger down but router inactive: reinstalling hook")
                self._hook.reinstall()
                c.down = {v for g in trig.groups for v in g if async_down(v)}
                self._mismatch_ms = 0
        else:
            self._mismatch_ms = 0
        if c.active and not real:      # 離した keyup を取りこぼした
            log.warning("trigger released without keyup: resetting")
            c.reset()
