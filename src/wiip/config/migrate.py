"""設定/テーマのバージョン移行（段階関数）。"""
from __future__ import annotations

import copy
import shutil
from pathlib import Path
from typing import Callable

from .defaults import CONFIG_VERSION

THEME_VERSION = 1


def _v0_to_v1(d: dict) -> dict:
    """schema_version 欠落（v0）を v1 へ。既知キーはそのまま、版を付与する。"""
    d["schema_version"] = 1
    return d


ICON_RENAMES = {
    "black-hole": "ember", "classic": "sky", "developer": "terminal", "holo": "pastel",
    "keycap": "silver", "master": "gold", "meta-loop": "lavender", "rose-pine": "dusk",
    "summer": "citrus", "synthwave-sunset": "neon",
}


def _v1_to_v2(d: dict) -> dict:
    """既定値の変更（旧既定のままなら新既定へ）とアイコン名の読み替え。"""
    f = d.get("features")
    if isinstance(f, dict):
        pv, cli = f.get("preview"), f.get("cli")
        if isinstance(pv, dict) and pv.get("enabled") is False:
            pv["enabled"] = True
        if isinstance(cli, dict) and cli.get("enabled") is True and not cli.get("url_scheme"):
            cli["enabled"] = False
    w = d.get("window")
    if isinstance(w, dict) and w.get("blur") is True:
        w["blur"] = False
    g = d.get("general")
    if isinstance(g, dict) and g.get("icon_variant") in ICON_RENAMES:
        g["icon_variant"] = ICON_RENAMES[g["icon_variant"]]
    return d


def _v2_to_v3(d: dict) -> dict:
    """ウィンドウの透過の既定 50% → 5%。旧既定のまま（0.5）なら新既定へ。"""
    w = d.get("window")
    if isinstance(w, dict) and w.get("transparency") == 0.5:
        w["transparency"] = 0.05
    return d


CONFIG_MIGRATIONS: dict[int, Callable[[dict], dict]] = {0: _v0_to_v1, 1: _v1_to_v2, 2: _v2_to_v3}
THEME_MIGRATIONS: dict[int, Callable[[dict], dict]] = {0: _v0_to_v1}


class TooNew(Exception):
    """ファイルの版がアプリより新しい。"""

    def __init__(self, version: int) -> None:
        super().__init__(f"schema_version {version} is newer than supported")
        self.version = version


def migrate(data: dict, kind: str = "config") -> tuple[dict, int]:
    """(新データ, 元バージョン) を返す。入力は破壊しない。"""
    current = CONFIG_VERSION if kind == "config" else THEME_VERSION
    table = CONFIG_MIGRATIONS if kind == "config" else THEME_MIGRATIONS
    ver = data.get("schema_version", 0)
    if not isinstance(ver, int) or isinstance(ver, bool) or ver < 0:
        ver = 0
    if ver > current:
        raise TooNew(ver)
    out, v = copy.deepcopy(data), ver
    while v < current:
        out = table[v](out)
        v += 1
        out["schema_version"] = v
    return out, ver


def backup(path: Path, old_version: int) -> Path | None:
    dst = path.with_name(f"{path.name}.bak.{old_version}")
    if path.exists() and not dst.exists():
        shutil.copy2(path, dst)
        return dst
    return None
