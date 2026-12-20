"""stash.json の読み書きと、常駐なしで動く救済処理（Qt 非依存）。"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from .. import paths
from ..core.stash_model import StashEntry, safe_original
from ..platform import windows
from ..platform.monitors import ScreenMap

log = logging.getLogger("wiip.stash")
MAX_ENTRIES = 256


def stash_path() -> Path:
    return paths.data_dir() / "stash.json"


def load() -> list[StashEntry]:
    """壊れたファイルは空として扱う（退避はしない。次回保存で上書きされる）。"""
    try:
        raw = json.loads(stash_path().read_text(encoding="utf-8"))
        items = raw.get("entries", []) if isinstance(raw, dict) else []
    except (OSError, ValueError):
        return []
    out = [e for e in (StashEntry.from_dict(d) for d in items[:MAX_ENTRIES]) if e]
    return out


def save(entries: list[StashEntry]) -> None:
    """アトミックに保存する。空なら空のリストを書く。"""
    p = stash_path()
    tmp = p.with_name(p.name + ".tmp")
    try:
        tmp.write_text(json.dumps({"version": 1, "entries": [e.to_dict() for e in entries]},
                                  indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        log.exception("stash.json save failed")


def restore_windows(entries: list[StashEntry], screens: ScreenMap | None = None) -> int:
    """生きているウィンドウを元の枠へ戻す。戻した数を返す。Qt もメインスレッドも要らない。"""
    screens = screens or ScreenMap.snapshot()
    infos = screens.infos()
    n = 0
    for e in entries:
        try:
            if not windows.same_window(e.hwnd, e.pid, e.exe):
                continue
            target = safe_original(e.original, infos)
            windows.restore(e.hwnd)
            windows.place(e.hwnd, target)
            if e.maximized:
                windows.maximize(e.hwnd)
            n += 1
        except Exception:
            log.exception("restore %s failed", e.hwnd)
    return n


def rescue() -> int:
    """`wiip rescue`: 取り残されたウィンドウを戻して stash.json を空にする。"""
    entries = load()
    n = restore_windows(entries)
    save([])
    return n
