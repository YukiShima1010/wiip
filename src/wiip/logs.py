"""ロギング設定。"""
from __future__ import annotations

import faulthandler
import logging
import logging.handlers
import sys
import threading

from . import paths

_fault_file = None


def setup(level: str = "INFO", console: bool = False) -> None:
    global _fault_file
    root = logging.getLogger("wiip")
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    if root.handlers:
        return
    fh = logging.handlers.RotatingFileHandler(paths.sub("logs") / "wiip.log", maxBytes=1_000_000,
                                              backupCount=3, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(fh)
    if console:
        root.addHandler(logging.StreamHandler())
    try:
        _fault_file = open(paths.sub("logs") / "fault.log", "a", encoding="utf-8")
        faulthandler.enable(_fault_file)
    except OSError:
        pass
    log = logging.getLogger("wiip")

    def hook(t, v, tb):
        log.error("unhandled exception", exc_info=(t, v, tb))

    sys.excepthook = hook
    threading.excepthook = lambda a: log.error("thread exception", exc_info=(a.exc_type, a.exc_value, a.exc_traceback))


# Qt の警告のうち、無害で大量に出るもの（ログに出さない）。
# - 20ms の単発タイマー（QComboBox が内部で使う）は、Windows の高精度タイマーの上限（約 16 個）を超えると
#   Qt が通常のタイマーに落として警告する。動作に影響は無い。
QT_NOISE = ("Failed to create a precise timer",)


def qt_message(mode, context, message: str) -> None:
    """qInstallMessageHandler 用: Qt のメッセージを wiip のログへ流す（既知の無害な警告は捨てる）。"""
    if any(n in message for n in QT_NOISE):
        return
    from PySide6.QtCore import QtMsgType
    level = {QtMsgType.QtDebugMsg: logging.DEBUG, QtMsgType.QtInfoMsg: logging.INFO,
             QtMsgType.QtWarningMsg: logging.WARNING}.get(mode, logging.ERROR)
    logging.getLogger("wiip.qt").log(level, "%s", message)


def install_qt_handler() -> None:
    from PySide6.QtCore import qInstallMessageHandler
    qInstallMessageHandler(qt_message)


def set_level(level: str) -> None:
    logging.getLogger("wiip").setLevel(getattr(logging, level.upper(), logging.INFO))
