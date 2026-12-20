"""WH_KEYBOARD_LL を専用スレッドで張る。コールバックは極力軽く。"""
from __future__ import annotations

import collections
import ctypes
import logging
import threading
from typing import Callable

from . import win32 as W
from .inject import WIIP_TAG

log = logging.getLogger("wiip.hook")
# callback(vk, down, injected_by_us, is_repeat) -> True なら抑止
Callback = Callable[[int, bool, bool], bool]
_DOWN = (W.WM_KEYDOWN, W.WM_SYSKEYDOWN)


class KeyboardHookThread(threading.Thread):
    def __init__(self, callback: Callback) -> None:
        super().__init__(daemon=True, name="wiip-keyhook")
        self._cb = callback
        self._tid = 0
        self._hook = None
        self._ready = threading.Event()
        self.errors: collections.deque = collections.deque(maxlen=20)   # フック内で I/O しない
        self._proc = W.HOOKPROC(self._on_event)     # GC 防止のため属性に保持

    def _on_event(self, n_code, w_param, l_param):
        try:
            if n_code == 0:
                k = ctypes.cast(l_param, ctypes.POINTER(W.KBDLLHOOKSTRUCT)).contents
                if k.dwExtraInfo != WIIP_TAG:
                    down = w_param in _DOWN
                    if self._cb(k.vkCode, down, bool(k.flags & W.LLKHF_INJECTED)):
                        return 1
        except Exception as e:  # 例外時は通す
            self.errors.append(repr(e))
        return W.user32.CallNextHookEx(None, n_code, w_param, l_param)

    def _install(self) -> None:
        self._hook = W.user32.SetWindowsHookExW(W.WH_KEYBOARD_LL, self._proc, W.kernel32.GetModuleHandleW(None), 0)

    def run(self) -> None:
        self._tid = W.kernel32.GetCurrentThreadId()
        self._install()
        self._ready.set()
        msg = W.MSG()
        while W.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x8001:     # WM_APP+1: 張り直し
                if self._hook:
                    W.user32.UnhookWindowsHookEx(self._hook)
                self._install()
        if self._hook:
            W.user32.UnhookWindowsHookEx(self._hook)
            self._hook = None

    def start_and_wait(self, timeout: float = 3.0) -> bool:
        self.start()
        return self._ready.wait(timeout) and bool(self._hook)

    def reinstall(self) -> None:
        if self._tid:
            W.user32.PostThreadMessageW(self._tid, 0x8001, 0, 0)

    def stop(self) -> None:
        if self._tid:
            W.user32.PostThreadMessageW(self._tid, W.WM_QUIT, 0, 0)
        if self.is_alive():
            self.join(2.0)


def async_down(vk: int) -> bool:
    return bool(W.user32.GetAsyncKeyState(vk) & 0x8000)
