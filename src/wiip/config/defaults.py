"""設定スキーマ v1 と既定値。"""
from __future__ import annotations

from .schema import Field as F

CONFIG_VERSION = 3

_ACTION = F("any_nullable_str", None, max_len=64)
_SLOT = lambda d: F("any_nullable_str", d, max_len=64)  # noqa: E731

DEFAULT_BINDINGS = [
    {"action": a, "keys": k, "with_trigger": True} for a, k in [
        ("cycle:left", ["Left"]), ("cycle:right", ["Right"]), ("top_half", ["Up"]), ("bottom_half", ["Down"]),
        ("top_left_quarter", ["U"]), ("top_right_quarter", ["I"]),
        ("bottom_left_quarter", ["J"]), ("bottom_right_quarter", ["K"]),
        ("maximize", ["Enter"]), ("almost_maximize", ["A"]), ("center", ["C"]), ("undo", ["Z"]),
        ("initial_frame", ["Backspace"]), ("left_third", ["1"]), ("center_third", ["2"]), ("right_third", ["3"]),
        ("left_two_thirds", ["Q"]), ("right_two_thirds", ["E"]), ("larger", ["Equals"]), ("smaller", ["Minus"]),
        ("prev_screen", ["PageUp"]), ("next_screen", ["PageDown"]), ("minimize", ["M"]),
        ("stash", ["H"]), ("unstash_all", ["Shift", "H"]),
    ]
]

_BINDING = {
    "action": F("str", "", max_len=64),
    "keys": F("keys", []),
    "with_trigger": F("bool", True),
}
_NAME = F("i18n_str", "", max_len=64)
_ID = F("regex", "x", pattern=r"[a-z0-9][a-z0-9-]{0,31}", max_len=32)

DEFAULT_CYCLES = [
    {"id": "left", "name": {"ja": "左サイクル", "en": "Left cycle"},
     "items": ["left_half", "left_two_thirds", "left_third"]},
    {"id": "right", "name": {"ja": "右サイクル", "en": "Right cycle"},
     "items": ["right_half", "right_two_thirds", "right_third"]},
]

_ZONES = ("left", "right", "top", "bottom", "top_left", "top_right", "bottom_left", "bottom_right")
_ZONE_DEF = {"left": "left_half", "right": "right_half", "top": "maximize", "bottom": None,
             "top_left": "top_left_quarter", "top_right": "top_right_quarter",
             "bottom_left": "bottom_left_quarter", "bottom_right": "bottom_right_quarter"}
_SLOT_DEF = {"right": "right_half", "top_right": "top_right_quarter", "top": "top_half",
             "top_left": "top_left_quarter", "left": "left_half", "bottom_left": "bottom_left_quarter",
             "bottom": "bottom_half", "bottom_right": "bottom_right_quarter"}

CONFIG_SCHEMA: dict = {
    "schema_version": F("int", CONFIG_VERSION, 0, 10_000),
    "general": {
        "language": F("str", "system", max_len=16),
        "autostart": F("bool", False),
        "tray": F("bool", True),
        "toast": F("bool", True),
        "excluded_apps": F("list", [], item=F("str", "", max_len=64)),
        "log_level": F("enum", "INFO", choices=("DEBUG", "INFO", "WARNING", "ERROR")),
        "icon_variant": F("str", "black", max_len=32),
        "hello_done": F("bool", False),
    },
    "window": {
        "transparency": F("float", 0.05, 0.0, 0.95),
        "blur": F("bool", False),
    },
    "update": {
        "check": F("bool", True),
        "skip_version": F("str", "", max_len=40),
        "notified_version": F("str", "", max_len=40),
    },
    "trigger": {"keys": F("keys", ["Win", "Alt", "LCtrl"])},
    "layout": {
        "outer_padding": F("int", 0, 0, 200),
        "inner_padding": F("int", 0, 0, 200),
        "almost_maximize_ratio": F("float", 0.9, 0.5, 1.0),
    },
    "animation": {
        "overlay": F("bool", True), "speed": F("float", 1.0, 0.25, 4.0), "windows": F("bool", False),
    },
    "glass": {
        "backend": F("enum", "auto", choices=("auto", "snapshot", "tint")),
        "respect_os_transparency": F("bool", True),
    },
    "theme": {
        "mode": F("enum", "fixed", choices=("fixed", "system")),
        "id": F("str", "blue-hawaii", max_len=40),
        "light_id": F("str", "frost-light", max_len=40),
        "dark_id": F("str", "frost-dark", max_len=40),
        "respect_high_contrast": F("bool", True),
    },
    "features": {
        "radial_menu": {
            "enabled": F("bool", True),
            "directions": F("enum", 8, choices=(4, 8)),
            "dead_zone": F("int", 20, 0, 200),
            "show_delay_ms": F("int", 0, 0, 2000),
            "slots": {k: _SLOT(v) for k, v in _SLOT_DEF.items()},
            "center_action": _SLOT(None),
            "space_action": _SLOT("maximize"),
        },
        "preview": {"enabled": F("bool", True)},
        "keybinds": {"enabled": F("bool", True), "bindings": F("list", DEFAULT_BINDINGS, item=_BINDING)},
        "window_ops": {"enabled": F("bool", True), "move_step": F("int", 40, 1, 500),
                       "resize_step": F("int", 40, 1, 500)},
        "cycle": {"enabled": F("bool", True), "reset_ms": F("int", 1500, 100, 10000),
                  "cycles": F("list", DEFAULT_CYCLES, item={
                      "id": _ID, "name": _NAME, "items": F("list", [], item=F("str", "", max_len=64))})},
        "stash": {"enabled": F("bool", True), "peek": F("int", 12, 2, 100),
                  "reveal_delay_ms": F("int", 200, 0, 3000), "hide_delay_ms": F("int", 300, 0, 3000),
                  "resume_on_start": F("bool", True)},
        "drag_snap": {"enabled": F("bool", True), "preview": F("bool", True), "edge_px": F("int", 4, 1, 50), "corner_px": F("int", 48, 8, 300),
                      "excluded_apps": F("list", [], item=F("str", "", max_len=64)),
                      "zones": {k: _SLOT(v) for k, v in _ZONE_DEF.items()}},
        "trackpad": {"enabled": F("bool", False), "fingers": F("enum", 3, choices=(3, 4))},
        "cli": {"enabled": F("bool", False), "url_scheme": F("bool", False)},
    },
    "custom_actions": F("list", [], item={
        "id": _ID, "name": _NAME, "unit": F("enum", "fraction", choices=("fraction", "px")),
        "rect": F("list", [0, 0, 0.5, 1], item=F("float", 0, -100000, 100000)),
        "anchor": F("enum", "top_left", choices=("top_left", "center")),
    }),
}
