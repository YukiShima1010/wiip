"""ウィンドウの列挙・取得・配置・権限判定。"""
from __future__ import annotations

import ctypes
import logging
import os

from ..core.geometry import Rect
from . import win32 as W

log = logging.getLogger("wiip.win")
_SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow",
                 "XamlExplorerHostIslandWindow"}
_own_pid = os.getpid()


def _rect(r) -> Rect:
    return Rect(r.left, r.top, r.right - r.left, r.bottom - r.top)


def class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    W.user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def title(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    W.user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def pid_of(hwnd: int) -> int:
    pid = W.w.DWORD()
    W.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def exe_name(hwnd: int) -> str:
    h = W.kernel32.OpenProcess(W.PROCESS_QUERY_LIMITED_INFORMATION, False, pid_of(hwnd))
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        n = W.w.DWORD(520)
        if W.kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value)
        return ""
    finally:
        W.kernel32.CloseHandle(h)


def _self_elevated() -> bool:
    return _token_elevated(W.kernel32.GetCurrentProcess()) or False


def _token_elevated(hproc) -> bool | None:
    tok = W.HANDLE()
    if not W.advapi32.OpenProcessToken(hproc, W.TOKEN_QUERY, ctypes.byref(tok)):
        return None
    try:
        val, ret = W.w.DWORD(), W.w.DWORD()
        if W.advapi32.GetTokenInformation(tok, W.TokenElevation, ctypes.byref(val), 4, ctypes.byref(ret)):
            return bool(val.value)
        return None
    finally:
        W.kernel32.CloseHandle(tok)


_SELF_ELEVATED = None


def is_elevated_window(hwnd: int) -> bool:
    """対象が自分より高い権限で動いている（＝操作できない）可能性が高いか。"""
    global _SELF_ELEVATED
    if _SELF_ELEVATED is None:
        _SELF_ELEVATED = _self_elevated()
    if _SELF_ELEVATED:
        return False
    h = W.kernel32.OpenProcess(W.PROCESS_QUERY_LIMITED_INFORMATION, False, pid_of(hwnd))
    if not h:
        return True
    try:
        r = _token_elevated(h)
        return True if r is None else r
    finally:
        W.kernel32.CloseHandle(h)


def is_valid(hwnd: int) -> bool:
    return bool(hwnd) and bool(W.user32.IsWindow(hwnd))


def is_hung(hwnd: int) -> bool:
    return bool(W.user32.IsHungAppWindow(hwnd))


def is_maximized(hwnd: int) -> bool:
    return bool(W.user32.IsZoomed(hwnd))


def is_minimized(hwnd: int) -> bool:
    return bool(W.user32.IsIconic(hwnd))


_allowed_own: set[int] = set()


def allow_own_window(hwnd: int, allow: bool) -> None:
    """自プロセスの窓を配置対象にする許可リスト（ハローの練習窓用。閉じるときは必ず解除する）。"""
    if allow:
        _allowed_own.add(hwnd)
    else:
        _allowed_own.discard(hwnd)


def foreground_window(own_pid: int | None = None) -> int | None:
    hwnd = W.hwnd_of(W.user32.GetForegroundWindow())
    if not hwnd or class_name(hwnd) in _SKIP_CLASSES:
        return None
    if pid_of(hwnd) == (own_pid if own_pid is not None else _own_pid) and hwnd not in _allowed_own:
        return None
    return hwnd


def frame_rect(hwnd: int) -> Rect | None:
    """見た目の枠（影を除く）。"""
    fr = W.w.RECT()
    if W.dwmapi.DwmGetWindowAttribute(hwnd, W.DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(fr), ctypes.sizeof(fr)) == 0:
        return _rect(fr)
    wr = W.w.RECT()
    return _rect(wr) if W.user32.GetWindowRect(hwnd, ctypes.byref(wr)) else None


def can_resize(hwnd: int) -> bool:
    return bool(W.user32.GetWindowLongW(hwnd, W.GWL_STYLE) & W.WS_THICKFRAME)


def place(hwnd: int, target: Rect) -> bool:
    """見た目の枠が target に一致するよう配置する。失敗（権限不足など）は False。"""
    if W.user32.IsZoomed(hwnd):
        W.user32.ShowWindow(hwnd, W.SW_RESTORE)
    elif W.user32.IsIconic(hwnd):
        W.user32.ShowWindow(hwnd, W.SW_RESTORE)
    wr, fr = W.w.RECT(), W.w.RECT()
    if not W.user32.GetWindowRect(hwnd, ctypes.byref(wr)):
        return False
    if W.dwmapi.DwmGetWindowAttribute(hwnd, W.DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(fr), ctypes.sizeof(fr)) != 0:
        fr = wr
    l, t = fr.left - wr.left, fr.top - wr.top
    r, b = wr.right - fr.right, wr.bottom - fr.bottom
    x, y, w_, h_ = target
    if not can_resize(hwnd):   # リサイズ不可: 現サイズのまま中央寄せ
        cw, ch = fr.right - fr.left, fr.bottom - fr.top
        x, y = target.x + (target.w - cw) // 2, target.y + (target.h - ch) // 2
        return bool(W.user32.SetWindowPos(hwnd, None, x - l, y - t, 0, 0,
                                          W.SWP_NOZORDER | W.SWP_NOACTIVATE | W.SWP_NOSIZE))
    return bool(W.user32.SetWindowPos(hwnd, None, x - l, y - t, w_ + l + r, h_ + t + b,
                                      W.SWP_NOZORDER | W.SWP_NOACTIVATE))


def maximize(hwnd: int) -> bool:
    return bool(W.user32.ShowWindow(hwnd, W.SW_MAXIMIZE)) or bool(W.user32.IsZoomed(hwnd))


def minimize(hwnd: int) -> None:
    W.user32.ShowWindow(hwnd, W.SW_MINIMIZE)


def close(hwnd: int) -> None:
    W.user32.PostMessageW(hwnd, W.WM_CLOSE, 0, 0)


def activate(hwnd: int) -> bool:
    if W.user32.IsIconic(hwnd):
        W.user32.ShowWindow(hwnd, W.SW_RESTORE)
    return bool(W.user32.SetForegroundWindow(hwnd))


def _is_app_window(hwnd: int) -> bool:
    if not W.user32.IsWindowVisible(hwnd) or W.user32.IsIconic(hwnd):
        return False
    if class_name(hwnd) in _SKIP_CLASSES:
        return False
    cloaked = ctypes.c_int(0)
    W.dwmapi.DwmGetWindowAttribute(hwnd, W.DWMWA_CLOAKED, ctypes.byref(cloaked), 4)
    if cloaked.value:
        return False
    ex = W.user32.GetWindowLongW(hwnd, W.GWL_EXSTYLE)
    if ex & W.WS_EX_TOOLWINDOW or ex & W.WS_EX_NOACTIVATE:
        return False
    if W.user32.GetWindow(hwnd, W.GW_OWNER) and not ex & W.WS_EX_APPWINDOW:
        return False
    if pid_of(hwnd) == _own_pid:
        return False
    return not (not title(hwnd))


def list_app_windows(include_minimized: bool = False) -> list[int]:
    out: list[int] = []

    def cb(hwnd, _lp):
        h = W.hwnd_of(hwnd)
        if _is_app_window(h) or (include_minimized and W.user32.IsWindowVisible(h) and title(h)
                                  and pid_of(h) != _own_pid and class_name(h) not in _SKIP_CLASSES
                                  and not W.user32.GetWindow(h, W.GW_OWNER)):
            out.append(h)
        return True

    proc = W.WNDENUMPROC(cb)
    W.user32.EnumWindows(proc, 0)
    return out


def cursor_pos():
    p = W.POINT()
    W.user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def restore(hwnd: int) -> None:
    """最大化・最小化を通常状態へ戻す。"""
    if W.user32.IsZoomed(hwnd) or W.user32.IsIconic(hwnd):
        W.user32.ShowWindow(hwnd, W.SW_RESTORE)


def key_down(vk: int) -> bool:
    """物理キー/ボタンが今押されているか（GetAsyncKeyState）。"""
    return bool(W.user32.GetAsyncKeyState(vk) & 0x8000)


def same_window(hwnd: int, pid: int, exe: str) -> bool:
    """保存しておいた (hwnd, pid, exe) が今も同じウィンドウを指しているか。"""
    return is_valid(hwnd) and pid_of(hwnd) == pid and exe_name(hwnd).lower() == exe.lower()
