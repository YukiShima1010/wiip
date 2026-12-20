"""Win32 DLL・構造体・定数・関数宣言（ctypes はこのパッケージ内だけで使う）。

呼ぶ関数はすべて argtypes/restype を宣言する。HWND/HANDLE は Python 側では int。
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes as w

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
shcore = ctypes.WinDLL("shcore", use_last_error=True)

LRESULT = ctypes.c_ssize_t
HWND = ctypes.c_void_p
HANDLE = ctypes.c_void_p
ULONG_PTR = ctypes.c_size_t

# 定数
WH_KEYBOARD_LL = 13
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP, WM_QUIT, WM_CLOSE = 0x100, 0x101, 0x104, 0x105, 0x12, 0x10
LLKHF_INJECTED = 0x10
SW_MINIMIZE, SW_MAXIMIZE, SW_RESTORE = 6, 3, 9
SWP_NOZORDER, SWP_NOACTIVATE, SWP_NOSIZE, SWP_NOMOVE = 0x4, 0x10, 0x1, 0x2
GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_THICKFRAME, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE = 0x40000, 0x80, 0x40000, 0x08000000
GA_ROOTOWNER = 3
GW_OWNER = 4
MONITOR_DEFAULTTONEAREST = 2
DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14
DWMWA_USE_IMMERSIVE_DARK_MODE, DWMWA_WINDOW_CORNER_PREFERENCE, DWMWA_SYSTEMBACKDROP_TYPE = 20, 33, 38
WDA_EXCLUDEFROMCAPTURE = 0x11
INPUT_KEYBOARD, KEYEVENTF_KEYUP, KEYEVENTF_EXTENDEDKEY = 1, 2, 1
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY, TokenElevation = 0x8, 20
MDT_EFFECTIVE_DPI = 0
EVENT_SYSTEM_MOVESIZESTART, EVENT_SYSTEM_MOVESIZEEND = 0x000A, 0x000B
WINEVENT_OUTOFCONTEXT, WINEVENT_SKIPOWNPROCESS = 0x0, 0x2
OBJID_WINDOW = 0
VK_LBUTTON, VK_ESCAPE = 0x01, 0x1B
CTRL_C_EVENT, CTRL_BREAK_EVENT, CTRL_CLOSE_EVENT, CTRL_LOGOFF_EVENT, CTRL_SHUTDOWN_EVENT = 0, 1, 2, 5, 6


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", HWND), ("message", w.UINT), ("wParam", w.WPARAM), ("lParam", w.LPARAM),
                ("time", w.DWORD), ("pt", POINT)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", w.DWORD), ("scanCode", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD),
                ("szDevice", ctypes.c_wchar * 32)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD), ("time", w.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", w.DWORD), ("dwFlags", w.DWORD),
                ("time", w.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("u", _INPUTUNION)]


class MARGINS(ctypes.Structure):
    _fields_ = [("l", ctypes.c_int), ("r", ctypes.c_int), ("t", ctypes.c_int), ("b", ctypes.c_int)]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, w.WPARAM, w.LPARAM)
WNDENUMPROC = ctypes.WINFUNCTYPE(w.BOOL, HWND, w.LPARAM)
WINEVENTPROC = ctypes.WINFUNCTYPE(None, HANDLE, w.DWORD, HWND, ctypes.c_long, ctypes.c_long, w.DWORD, w.DWORD)
CONSOLECTRLPROC = ctypes.WINFUNCTYPE(w.BOOL, w.DWORD)
MONITORENUMPROC = ctypes.WINFUNCTYPE(w.BOOL, HANDLE, HANDLE, ctypes.POINTER(w.RECT), w.LPARAM)


def _sig(fn, argtypes, restype):
    fn.argtypes, fn.restype = argtypes, restype


_sig(user32.GetForegroundWindow, [], HWND)
_sig(user32.GetWindowRect, [HWND, ctypes.POINTER(w.RECT)], w.BOOL)
_sig(user32.IsWindow, [HWND], w.BOOL)
_sig(user32.IsWindowVisible, [HWND], w.BOOL)
_sig(user32.IsIconic, [HWND], w.BOOL)
_sig(user32.IsZoomed, [HWND], w.BOOL)
_sig(user32.IsHungAppWindow, [HWND], w.BOOL)
_sig(user32.ShowWindow, [HWND, ctypes.c_int], w.BOOL)
_sig(user32.SetWindowPos, [HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT], w.BOOL)
_sig(user32.GetClassNameW, [HWND, w.LPWSTR, ctypes.c_int], ctypes.c_int)
_sig(user32.GetWindowTextW, [HWND, w.LPWSTR, ctypes.c_int], ctypes.c_int)
_sig(user32.GetWindowThreadProcessId, [HWND, ctypes.POINTER(w.DWORD)], w.DWORD)
_sig(user32.GetWindowLongW, [HWND, ctypes.c_int], ctypes.c_long)
_sig(user32.GetAncestor, [HWND, w.UINT], HWND)
_sig(user32.GetWindow, [HWND, w.UINT], HWND)
_sig(user32.PostMessageW, [HWND, w.UINT, w.WPARAM, w.LPARAM], w.BOOL)
_sig(user32.SetForegroundWindow, [HWND], w.BOOL)
_sig(user32.EnumWindows, [WNDENUMPROC, w.LPARAM], w.BOOL)
_sig(user32.MonitorFromWindow, [HWND, w.DWORD], HANDLE)
_sig(user32.MonitorFromPoint, [POINT, w.DWORD], HANDLE)
_sig(user32.GetMonitorInfoW, [HANDLE, ctypes.POINTER(MONITORINFOEXW)], w.BOOL)
_sig(user32.EnumDisplayMonitors, [HANDLE, ctypes.POINTER(w.RECT), MONITORENUMPROC, w.LPARAM], w.BOOL)
_sig(user32.GetCursorPos, [ctypes.POINTER(POINT)], w.BOOL)
_sig(user32.SetWindowsHookExW, [ctypes.c_int, HOOKPROC, HANDLE, w.DWORD], HANDLE)
_sig(user32.UnhookWindowsHookEx, [HANDLE], w.BOOL)
_sig(user32.CallNextHookEx, [HANDLE, ctypes.c_int, w.WPARAM, w.LPARAM], LRESULT)
_sig(user32.GetMessageW, [ctypes.POINTER(MSG), HWND, w.UINT, w.UINT], ctypes.c_int)
_sig(user32.PostThreadMessageW, [w.DWORD, w.UINT, w.WPARAM, w.LPARAM], w.BOOL)
_sig(user32.SendInput, [w.UINT, ctypes.POINTER(INPUT), ctypes.c_int], w.UINT)
_sig(user32.GetAsyncKeyState, [ctypes.c_int], ctypes.c_short)
_sig(user32.SetWindowDisplayAffinity, [HWND, w.DWORD], w.BOOL)
_sig(user32.SetWinEventHook, [w.DWORD, w.DWORD, HANDLE, WINEVENTPROC, w.DWORD, w.DWORD, w.DWORD], HANDLE)
_sig(user32.UnhookWinEvent, [HANDLE], w.BOOL)

_sig(kernel32.GetModuleHandleW, [w.LPCWSTR], HANDLE)
_sig(kernel32.GetCurrentThreadId, [], w.DWORD)
_sig(kernel32.OpenProcess, [w.DWORD, w.BOOL, w.DWORD], HANDLE)
_sig(kernel32.CloseHandle, [HANDLE], w.BOOL)
_sig(kernel32.QueryFullProcessImageNameW, [HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)], w.BOOL)
_sig(kernel32.CreateMutexW, [HANDLE, w.BOOL, w.LPCWSTR], HANDLE)
_sig(kernel32.GetCurrentProcess, [], HANDLE)
_sig(kernel32.SetConsoleCtrlHandler, [CONSOLECTRLPROC, w.BOOL], w.BOOL)

_sig(advapi32.OpenProcessToken, [HANDLE, w.DWORD, ctypes.POINTER(HANDLE)], w.BOOL)
_sig(advapi32.GetTokenInformation, [HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)], w.BOOL)

_sig(dwmapi.DwmGetWindowAttribute, [HWND, w.DWORD, ctypes.c_void_p, w.DWORD], ctypes.c_long)
_sig(dwmapi.DwmSetWindowAttribute, [HWND, w.DWORD, ctypes.c_void_p, w.DWORD], ctypes.c_long)
_sig(dwmapi.DwmExtendFrameIntoClientArea, [HWND, ctypes.POINTER(MARGINS)], ctypes.c_long)
_sig(shcore.GetDpiForMonitor, [HANDLE, ctypes.c_int, ctypes.POINTER(w.UINT), ctypes.POINTER(w.UINT)], ctypes.c_long)


def hwnd_of(v) -> int:
    return int(v) if v else 0
