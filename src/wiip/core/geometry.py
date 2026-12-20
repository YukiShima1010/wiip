"""矩形・点などの幾何ユーティリティ（物理 px。Qt/ctypes 非依存）。"""
from __future__ import annotations

from typing import NamedTuple


class Point(NamedTuple):
    x: int
    y: int


class Rect(NamedTuple):
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @property
    def center(self) -> Point:
        return Point(self.x + self.w // 2, self.y + self.h // 2)

    def contains(self, p: Point) -> bool:
        return self.x <= p.x < self.right and self.y <= p.y < self.bottom

    def inset(self, left: int, top: int, right: int, bottom: int) -> "Rect":
        return Rect(self.x + left, self.y + top, max(1, self.w - left - right), max(1, self.h - top - bottom))

    def near(self, other: "Rect", tol: int = 2) -> bool:
        return all(abs(a - b) <= tol for a, b in zip(self, other))


class MonitorInfo(NamedTuple):
    """core 用の軽量なモニタ情報（物理 px）。"""
    id: int
    rect: Rect
    work: Rect
    scale: float = 1.0
    primary: bool = False


def clamp_rect(r: Rect, bounds: Rect) -> Rect:
    """r を bounds の内側に収める（大きければ縮める）。"""
    w, h = min(r.w, bounds.w), min(r.h, bounds.h)
    x = min(max(r.x, bounds.x), bounds.right - w)
    y = min(max(r.y, bounds.y), bounds.bottom - h)
    return Rect(x, y, w, h)
