"""状態を持つだけの機能（ON/OFF は他のコンポーネントが config を見て反映する）。"""
from __future__ import annotations

from .base import Feature


class RadialMenuFeature(Feature):
    key = "radial_menu"


class PreviewFeature(Feature):
    key = "preview"


class WindowOpsFeature(Feature):
    key = "window_ops"


class CycleFeature(Feature):
    key = "cycle"


class KeybindsFeature(Feature):
    key = "keybinds"
