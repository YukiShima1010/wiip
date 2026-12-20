"""データディレクトリ解決。WIIP_HOME があればそれを使う。"""
from __future__ import annotations

import os
from pathlib import Path

from . import APP_ID


def data_dir() -> Path:
    env = os.environ.get("WIIP_HOME")
    base = Path(env) if env else Path(os.environ.get("APPDATA", str(Path.home()))) / APP_ID
    base.mkdir(parents=True, exist_ok=True)
    return base


def sub(name: str) -> Path:
    p = data_dir() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def resource_dir() -> Path:
    return Path(__file__).parent / "resources"
