"""ドラッグスナップのゾーン判定。"""
from __future__ import annotations

from .geometry import MonitorInfo, Point


def zone_at(cursor: Point, mon: MonitorInfo, others: tuple[MonitorInfo, ...], edge: int, corner: int) -> str | None:
    """カーソルがモニタ外周の端/角にあればゾーン名。隣にモニタがある辺は無効。"""
    r = mon.rect

    def has_neighbor(side: str) -> bool:
        for o in others:
            if o.id == mon.id:
                continue
            if side == "left" and o.rect.right == r.x and o.rect.y < r.bottom and o.rect.bottom > r.y:
                return True
            if side == "right" and o.rect.x == r.right and o.rect.y < r.bottom and o.rect.bottom > r.y:
                return True
            if side == "top" and o.rect.bottom == r.y and o.rect.x < r.right and o.rect.right > r.x:
                return True
            if side == "bottom" and o.rect.y == r.bottom and o.rect.x < r.right and o.rect.right > r.x:
                return True
        return False

    near = {"left": cursor.x < r.x + edge, "right": cursor.x >= r.right - edge,
            "top": cursor.y < r.y + edge, "bottom": cursor.y >= r.bottom - edge}
    for s in near:
        if near[s] and has_neighbor(s):
            near[s] = False
    if not any(near.values()):
        return None
    in_h = cursor.x - r.x < corner or r.right - cursor.x <= corner
    in_v = cursor.y - r.y < corner or r.bottom - cursor.y <= corner
    left_side = cursor.x - r.x < corner
    top_side = cursor.y - r.y < corner
    if (near["top"] or near["bottom"]) and in_h:
        return ("top" if near["top"] else "bottom") + "_" + ("left" if left_side else "right")
    if (near["left"] or near["right"]) and in_v:
        return ("top" if top_side else "bottom") + "_" + ("left" if near["left"] else "right")
    for s in ("left", "right", "top", "bottom"):
        if near[s]:
            return s
    return None
