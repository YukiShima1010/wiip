"""自分自身を起動するコマンドの組み立て（ソース実行と PyInstaller の exe の両方に対応）。

- ソース実行: pythonw.exe -m wiip … / pythonw.exe -m wiip.cli …
- exe（packaging/wiip.spec）: wiip.exe …。wiip.exe は第 1 引数が CLI のサブコマンドなら CLI として動く
  （packaging/entry_gui.py）。コンソールに出力したいときは同じフォルダの wiip-cli.exe を使う。
"""
from __future__ import annotations

import os
import sys

# cli.build_parser のサブコマンド（tests/test_release.py が一致を検査する）
CLI_COMMANDS = frozenset({"start", "status", "pause", "resume", "quit", "settings", "hello", "reload",
                          "rescue", "list", "run", "url"})


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _pythonw() -> str:
    exe = sys.executable
    pw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return pw if os.path.exists(pw) else exe


def gui_exe() -> str:
    """exe のとき wiip.exe（wiip-cli.exe から呼ばれても GUI 側を返す）。"""
    return os.path.join(os.path.dirname(sys.executable), "wiip.exe")


def app_argv(*args: str) -> list[str]:
    """常駐アプリを起動する argv。"""
    if is_frozen():
        return [gui_exe(), *args]
    return [_pythonw(), "-m", "wiip", *args]


def cli_argv(*args: str) -> list[str]:
    """CLI を（コンソールなしで）起動する argv。URL スキームのハンドラ用。"""
    if is_frozen():
        return [gui_exe(), *args]
    return [_pythonw(), "-m", "wiip.cli", *args]


def to_command_line(argv: list[str]) -> str:
    """レジストリに書くコマンドライン。各要素を引用符で囲む（"%1" もそのまま囲む）。"""
    return " ".join('"' + a.replace('"', '') + '"' for a in argv)
