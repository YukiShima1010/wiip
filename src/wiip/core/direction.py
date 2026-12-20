"""カーソル移動量から方向を判定する純粋ロジック。"""
from __future__ import annotations

import math
from enum import Enum


class Direction(Enum):
    """値は数学的角度（右=0°、反時計回り、45° 刻み）。"""
    RIGHT = 0
    TOP_RIGHT = 45
    TOP = 90
    TOP_LEFT = 135
    LEFT = 180
    BOTTOM_LEFT = 225
    BOTTOM = 270
    BOTTOM_RIGHT = 315


_ALL = list(Direction)
_CARDINAL = [Direction.RIGHT, Direction.TOP, Direction.LEFT, Direction.BOTTOM]


def classify(dx: float, dy: float, dead_zone: float, directions: int = 8) -> Direction | None:
    """画面座標 (y 下向き) の移動量から方向を返す。dead_zone 未満は None。directions は 4 か 8。"""
    if math.hypot(dx, dy) < dead_zone:
        return None
    angle = math.degrees(math.atan2(-dy, dx)) % 360
    if directions == 4:
        return _CARDINAL[int((angle + 45) // 90) % 4]
    return _ALL[int((angle + 22.5) // 45) % 8]


def slot_key(d: Direction) -> str:
    """設定の slots のキー名（right, top_right, ...）。"""
    return d.name.lower()
