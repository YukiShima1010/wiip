"""テーマスキーマ v1（値域の唯一の定義）と読み取りビュー。"""
from __future__ import annotations

from dataclasses import dataclass

from ..config.schema import Field as F, defaults, validate

_ID = F("regex", "custom", pattern=r"[a-z0-9][a-z0-9-]{0,39}", max_len=40)

THEME_SCHEMA: dict = {
    "schema_version": F("int", 1, 0, 1000),
    "id": _ID,
    "name": F("i18n_str", "Theme", max_len=64),
    "author": F("str", "", max_len=64),
    "appearance": F("enum", "dark", choices=("dark", "light")),
    "glass": {
        "blur_radius": F("float", 28, 0, 64), "tint": F("color", "#1E1E22"), "tint_alpha": F("float", 0.42, 0, 1),
        "saturation": F("float", 1.4, 0, 3), "noise": F("float", 0.04, 0, 0.2),
        "border_color": F("color", "#FFFFFF"), "border_alpha": F("float", 0.28, 0, 1),
        "border_width": F("float", 1.0, 0, 4), "shadow": F("float", 0.35, 0, 1),
        "shadow_radius": F("float", 24, 0, 64), "corner_radius": F("float", 14, 0, 40),
    },
    "radial": {
        "radius": F("int", 110, 60, 240), "inner_radius": F("int", 38, 0, 200),
        "shape": F("enum", "circle", choices=("circle", "rounded_square")),
        "segment_alpha": F("float", 0.10, 0, 1), "active_color": F("color", "#4C8DFF"),
        "active_alpha": F("float", 0.85, 0, 1), "glow": F("float", 0.5, 0, 1),
        "show_label": F("bool", False), "label_color": F("color", "#FFFFFF"),
    },
    "preview": {
        "padding": F("int", 8, 0, 40), "corner_radius": F("int", 14, 0, 40), "border_width": F("float", 1.5, 0, 6),
        "border_color": F("color", "#FFFFFF"), "border_alpha": F("float", 0.6, 0, 1),
        "fill_color": F("color", "#4C8DFF"), "fill_alpha": F("float", 0.18, 0, 1), "use_glass": F("bool", True),
    },
    "ui": {
        "accent": F("color", "#4C8DFF"), "text": F("color", "#FFFFFF"), "text_secondary": F("color", "#A8A8B3"),
        "control_fill": F("color", "#FFFFFF"), "control_fill_alpha": F("float", 0.08, 0, 1),
        "separator": F("color", "#FFFFFF"), "separator_alpha": F("float", 0.10, 0, 1),
        "window_tint": F("color", "#1E1E22"), "window_tint_alpha": F("float", 0.55, 0, 1),
    },
    "motion": {
        "duration_ms": F("int", 180, 0, 1000),
        "easing": F("enum", "out-cubic", choices=("linear", "out-cubic", "out-quint", "out-back")),
    },
}


def theme_defaults() -> dict:
    return defaults(THEME_SCHEMA)


def clean_theme(raw: dict) -> tuple[dict, list]:
    t, issues = validate(raw, THEME_SCHEMA)
    r = t["radial"]
    r["inner_radius"] = min(r["inner_radius"], r["radius"] - 20)
    return t, issues


@dataclass(frozen=True)
class Theme:
    data: dict
    builtin: bool = False

    @property
    def id(self) -> str:
        return self.data["id"]

    def display_name(self, lang: str) -> str:
        n = self.data["name"]
        if isinstance(n, str):
            return n
        return n.get(lang) or n.get("en") or next(iter(n.values()), self.id)

    def __getitem__(self, k: str):
        return self.data[k]
