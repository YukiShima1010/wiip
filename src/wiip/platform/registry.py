"""レジストリ読み取り/書き込み（OS 設定・自動起動・URL スキーム）。"""
from __future__ import annotations

import logging
import sys
import winreg

from .. import launch

log = logging.getLogger("wiip.registry")
_PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _read(path: str, name: str, default=None):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return default


def transparency_enabled() -> bool:
    return bool(_read(_PERSONALIZE, "EnableTransparency", 1))


def apps_use_dark() -> bool:
    return not bool(_read(_PERSONALIZE, "AppsUseLightTheme", 0))


def system_uses_light() -> bool:
    return bool(_read(_PERSONALIZE, "SystemUsesLightTheme", 0))


def high_contrast() -> bool:
    import ctypes
    from ctypes import wintypes

    class HC(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwFlags", wintypes.DWORD), ("lpszDefaultScheme", wintypes.LPWSTR)]
    hc = HC(ctypes.sizeof(HC), 0, None)
    ok = ctypes.windll.user32.SystemParametersInfoW(0x42, ctypes.sizeof(HC), ctypes.byref(hc), 0)  # SPI_GETHIGHCONTRAST
    return bool(ok and hc.dwFlags & 1)


def client_area_animation() -> bool:
    """「Windows でアニメーションを表示する」（SPI_GETCLIENTAREAANIMATION）。読めなければ True。"""
    import ctypes
    from ctypes import wintypes
    fn = ctypes.windll.user32.SystemParametersInfoW
    fn.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
    fn.restype = wintypes.BOOL
    v = wintypes.BOOL(1)
    try:
        ok = fn(0x1042, 0, ctypes.byref(v), 0)
    except OSError:
        return True
    return bool(v.value) if ok else True


def windows_snap_enabled() -> bool:
    return str(_read(r"Control Panel\Desktop", "WindowArrangementActive", "1")) == "1"


def ui_langid() -> int:
    """Windows の表示言語の LANGID（GetUserDefaultUILanguage）。"""
    import ctypes
    fn = ctypes.windll.kernel32.GetUserDefaultUILanguage
    fn.argtypes = []
    fn.restype = ctypes.c_ushort
    return int(fn())


def build_number() -> int:
    return sys.getwindowsversion().build


def autostart_command() -> str:
    return launch.to_command_line(launch.app_argv("--background"))


def url_command() -> str:
    return launch.to_command_line(launch.cli_argv("url", "%1"))


def autostart_enabled() -> bool:
    return _read(_RUN, "wiip") is not None


def set_autostart(on: bool) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, "wiip", 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, "wiip")
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        log.exception("autostart failed")
        return False


def refresh_commands() -> list[str]:
    """登録済みの自動起動・URL スキームが別の場所（移動前の exe・ソース版の Python）を指していたら、今の場所に直す。

    wiip 自身が書いた値（Run の "wiip"、Classes\\wiip）だけを対象にし、登録の有無は変えない。直した項目名を返す。
    """
    import os
    # ソース実行・テスト・WIIP_HOME 指定の実行からは書き換えない（開発中の Python に乗っ取らないため）
    if not launch.is_frozen() or os.environ.get("WIIP_HOME"):
        return []
    fixed: list[str] = []
    cur = _read(_RUN, "wiip")
    if cur is not None and cur != autostart_command() and set_autostart(True):
        fixed.append("autostart")
    if url_scheme_registered():
        cmd = _read(r"Software\Classes\wiip\shell\open\command", "")
        if cmd != url_command() and set_url_scheme(True):
            fixed.append("url_scheme")
    return fixed


def url_scheme_registered() -> bool:
    return _read(r"Software\Classes\wiip", "URL Protocol") is not None


def set_url_scheme(on: bool) -> bool:
    base = r"Software\Classes\wiip"
    try:
        if on:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base) as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:wiip")
                winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + r"\shell\open\command") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, url_command())
        else:
            for sub in (r"\shell\open\command", r"\shell\open", r"\shell", ""):
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, base + sub)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        log.exception("url scheme failed")
        return False
