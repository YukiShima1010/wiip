"""SendInput（自分が送ったキーはフックで識別して無視する）。"""
from __future__ import annotations

import ctypes

from . import win32 as W

WIIP_TAG = 0x57494950
VK_MASK = 0xE8  # 未割当キー。Win/Alt 単独解放によるメニュー起動を防ぐ


def _send(vk: int, up: bool) -> None:
    flags = W.KEYEVENTF_KEYUP if up else 0
    inp = W.INPUT(type=W.INPUT_KEYBOARD, u=W._INPUTUNION(ki=W.KEYBDINPUT(vk, 0, flags, 0, WIIP_TAG)))
    W.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(W.INPUT))


def tap(vk: int) -> None:
    _send(vk, False)
    _send(vk, True)


def mask_menu_keys() -> None:
    tap(VK_MASK)


def release_alt() -> None:
    """前面化ロック回避のため Alt の押し離しを送る。"""
    tap(0x12)
