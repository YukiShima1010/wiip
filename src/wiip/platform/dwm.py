"""DWM のバックドロップ（Acrylic 等）・角丸・ダークモード属性（設定画面用）。"""
from __future__ import annotations

import ctypes
import logging

from . import registry
from . import win32 as W

log = logging.getLogger("wiip.dwm")
DWMSBT_NONE, DWMSBT_MAINWINDOW, DWMSBT_TRANSIENTWINDOW, DWMSBT_TABBEDWINDOW = 1, 2, 3, 4
DWMWCP_ROUND = 2
ACRYLIC_MIN_BUILD = 22621
# 「ぼかしなしの素通し」は S6（spikes/s5_blur_off.py のアクセント素通し）で実機確認済み（2026-12-19、build 26300）。
# 別の環境で問題が出たら False に戻すと、window.blur の設定に関わらず常にぼかす。
BLUR_OFF_VERIFIED = True
# 「ぼかす」の作り方（S7 v2 の結果で決める。2026-12-19 時点は未決）。
# S7 v1: システムの Acrylic は透過度 0.95 でも空き・サイドバーが stripe=0（縞が細かすぎて「ぼけた」のか
# 「不透明」なのか区別できず）。ユーザーの目視では「透けていない」。v2 で背景の色の出方（color）を測る。
# "system"  = システムの Acrylic（DWMSBT_TRANSIENTWINDOW。S4 で確認した元の方式）
# "accent"  = 旧アクセント BLURBEHIND（S6 では black だった。不透明な層が無いので効けば一番透ける）
# "acrylic" = 旧アクセント ACRYLICBLURBEHIND（色の α を 1 にして、透け具合は色かぶせ＝透過度に任せる）
BLUR_MODE = "system"
BLUR_MODES = ("system", "accent", "acrylic")
KIND_ACCENT_BLUR = -3       # backdrop_kind の戻り値（DWMSBT_* と区別する独自値）
KIND_ACCENT_ACRYLIC = -4


def supports_backdrop() -> bool:
    return registry.build_number() >= ACRYLIC_MIN_BUILD


def _set_int(hwnd: int, attr: int, value: int) -> bool:
    v = ctypes.c_int(value)
    return W.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v)) == 0


def set_dark(hwnd: int, dark: bool) -> None:
    _set_int(hwnd, W.DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0)


def set_round_corners(hwnd: int) -> None:
    _set_int(hwnd, W.DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND)


def backdrop_kind(blur: bool) -> int:
    """設定の「背景をぼかす」から作り方を決める（素通しが未検証の間は常にぼかす）。"""
    if blur or not BLUR_OFF_VERIFIED:
        return {"accent": KIND_ACCENT_BLUR, "acrylic": KIND_ACCENT_ACRYLIC}.get(BLUR_MODE, DWMSBT_TRANSIENTWINDOW)
    return DWMSBT_NONE


def unavailable_reason() -> str | None:
    """ウィンドウの透過・ぼかしが効かない理由（設定画面の案内用）。効くなら None。"""
    if not supports_backdrop():
        return "build"
    if not registry.transparency_enabled():
        return "os_transparency"
    if registry.high_contrast():
        return "high_contrast"
    return None


def apply_backdrop(hwnd: int, kind: int = DWMSBT_TRANSIENTWINDOW) -> bool:
    """ぼかしか、ぼかしなしの素通しを設定する。使えなければ False（呼び出し側が色かぶせで代替）。

    S6 の実機結果（build 26300）: 素通しは「バックドロップなし + アクセント TRANSPARENTGRADIENT + フレーム拡張なし」
    だけで成立する。拡張すると黒くなるので、素通しのときは拡張を 0 に戻す。システムの Acrylic に戻すときはアクセントを解除する。
    S7: アクセントのぼかし（KIND_ACCENT_BLUR / KIND_ACCENT_ACRYLIC）も素通しと同じく「バックドロップなし + 拡張なし」で、
    アクセントの種類だけが違う（どれを使うかは BLUR_MODE）。
    """
    if not supports_backdrop():
        return False
    if kind in (DWMSBT_NONE, KIND_ACCENT_BLUR, KIND_ACCENT_ACRYLIC):
        ok = _set_int(hwnd, W.DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_NONE)
        m = W.MARGINS(0, 0, 0, 0)
        W.dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(m))
        accent, color = {KIND_ACCENT_BLUR: (ACCENT_ENABLE_BLURBEHIND, 0),
                         KIND_ACCENT_ACRYLIC: (ACCENT_ENABLE_ACRYLICBLURBEHIND, 0x01000000)}.get(
            kind, (ACCENT_ENABLE_TRANSPARENTGRADIENT, 0))
        return set_accent(hwnd, accent, color) and ok
    set_accent(hwnd, ACCENT_DISABLED, 0)
    ok = _set_int(hwnd, W.DWMWA_SYSTEMBACKDROP_TYPE, kind)
    m = W.MARGINS(-1, -1, -1, -1)
    ok = W.dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(m)) == 0 and ok
    return ok


# ---- 旧来のアクセント API（素通し＝S6 で実機確認済み、ぼかし＝S7 で採用）----
ACCENT_DISABLED, ACCENT_ENABLE_TRANSPARENTGRADIENT, ACCENT_ENABLE_BLURBEHIND = 0, 2, 3
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4
WCA_ACCENT_POLICY = 19


class _AccentPolicy(ctypes.Structure):
    _fields_ = [("state", ctypes.c_int), ("flags", ctypes.c_int), ("color", ctypes.c_uint), ("anim", ctypes.c_int)]


class _WcaData(ctypes.Structure):
    _fields_ = [("attrib", ctypes.c_int), ("data", ctypes.c_void_p), ("size", ctypes.c_size_t)]


def set_accent(hwnd: int, state: int, abgr: int = 0) -> bool:
    """SetWindowCompositionAttribute でアクセント（素通し/ぼかし）を設定する。abgr は 0xAABBGGRR。"""
    fn = ctypes.windll.user32.SetWindowCompositionAttribute
    fn.argtypes = [ctypes.c_void_p, ctypes.POINTER(_WcaData)]
    fn.restype = ctypes.c_int
    pol = _AccentPolicy(state, 2, abgr, 0)
    d = _WcaData(WCA_ACCENT_POLICY, ctypes.cast(ctypes.pointer(pol), ctypes.c_void_p), ctypes.sizeof(pol))
    return bool(fn(hwnd, ctypes.byref(d)))
