"""コンソールの終了イベント（閉じる・ログオフ・シャットダウン）の捕捉。"""
from __future__ import annotations

import logging
from typing import Callable

from . import win32 as W

log = logging.getLogger("wiip.console")
_proc = None        # GC させない


def install(on_exit: Callable[[int], None]) -> bool:
    """CLOSE/LOGOFF/SHUTDOWN で on_exit(event) を呼ぶ（別スレッドで呼ばれる）。Ctrl+C は呼ばない。"""
    global _proc

    def handler(event: int) -> bool:
        if event in (W.CTRL_CLOSE_EVENT, W.CTRL_LOGOFF_EVENT, W.CTRL_SHUTDOWN_EVENT):
            try:
                on_exit(event)
            except Exception:
                log.exception("exit handler failed")
        return False

    _proc = W.CONSOLECTRLPROC(handler)
    return bool(W.kernel32.SetConsoleCtrlHandler(_proc, True))
