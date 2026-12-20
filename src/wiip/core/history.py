"""ウィンドウごとの配置履歴（Undo / 元のサイズ）。"""
from __future__ import annotations

from .geometry import Rect

MAX_DEPTH = 20


class WindowHistory:
    def __init__(self) -> None:
        self._initial: dict[int, Rect] = {}
        self._stack: dict[int, list[Rect]] = {}

    def record(self, hwnd: int, before: Rect) -> None:
        """配置の直前の枠を記録する。"""
        self._initial.setdefault(hwnd, before)
        st = self._stack.setdefault(hwnd, [])
        st.append(before)
        del st[:-MAX_DEPTH]

    def initial(self, hwnd: int) -> Rect | None:
        return self._initial.get(hwnd)

    def pop_previous(self, hwnd: int) -> Rect | None:
        st = self._stack.get(hwnd)
        return st.pop() if st else None

    def previous(self, hwnd: int) -> Rect | None:
        st = self._stack.get(hwnd)
        return st[-1] if st else None

    def forget(self, hwnd: int) -> None:
        self._initial.pop(hwnd, None)
        self._stack.pop(hwnd, None)
