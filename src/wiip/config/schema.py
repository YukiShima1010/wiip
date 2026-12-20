"""宣言的スキーマ: 検証・クランプ・既定値埋め。設定とテーマで共有する。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
MAX_LIST = 256


@dataclass(frozen=True)
class Field:
    type: Literal["bool", "int", "float", "str", "enum", "color", "list", "map", "keys", "i18n_str",
                  "any_nullable_str", "regex"]
    default: Any = None
    min: float | None = None
    max: float | None = None
    choices: tuple = ()
    max_len: int = 128
    item: "Field | dict | None" = None       # list / map の要素
    pattern: str | None = None


Schema = dict  # str → Field | Schema


@dataclass(frozen=True)
class Issue:
    path: str
    message: str


def defaults(schema: Schema) -> dict:
    out = {}
    for k, v in schema.items():
        out[k] = defaults(v) if isinstance(v, dict) else _copy(v.default)
    return out


def _copy(v):
    import copy
    return copy.deepcopy(v)


def validate(data: Any, schema: Schema, path: str = "") -> tuple[dict, list[Issue]]:
    """data を schema に沿って検証し、常に完全な dict を返す。"""
    issues: list[Issue] = []
    if not isinstance(data, dict):
        if data is not None:
            issues.append(Issue(path or "/", "expected object"))
        return defaults(schema), issues
    out: dict = {}
    for k, spec in schema.items():
        p = f"{path}.{k}" if path else k
        if isinstance(spec, dict):
            out[k], sub = validate(data.get(k), spec, p)
            issues += sub
        else:
            if k in data:
                out[k] = _field(data[k], spec, p, issues)
            else:
                out[k] = _copy(spec.default)
    for k in data:
        if k not in schema:
            issues.append(Issue(f"{path}.{k}" if path else k, "unknown key ignored"))
    return out, issues


def _field(v: Any, f: Field, path: str, issues: list[Issue]) -> Any:
    def bad(msg="invalid value, default used"):
        issues.append(Issue(path, msg))
        return _copy(f.default)

    t = f.type
    if t == "bool":
        return v if isinstance(v, bool) else bad()
    if t in ("int", "float"):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
            return bad()
        v = int(round(v)) if t == "int" else float(v)
        lo = f.min if f.min is not None else v
        hi = f.max if f.max is not None else v
        c = min(max(v, lo), hi)
        if c != v:
            issues.append(Issue(path, "clamped"))
        return c
    if t == "str":
        return v[: f.max_len] if isinstance(v, str) else bad()
    if t == "any_nullable_str":
        if v is None:
            return None
        return v[: f.max_len] if isinstance(v, str) else bad()
    if t == "regex":
        return v if isinstance(v, str) and len(v) <= f.max_len and re.fullmatch(f.pattern or ".*", v) else bad()
    if t == "enum":
        return v if v in f.choices else bad()
    if t == "color":
        return v if isinstance(v, str) and _COLOR.match(v) else bad()
    if t == "keys":
        if not isinstance(v, list) or len(v) > 8 or not all(isinstance(x, str) and len(x) < 16 for x in v):
            return bad()
        return v
    if t == "i18n_str":
        if isinstance(v, str):
            return v[:f.max_len]
        if isinstance(v, dict):
            return {str(a)[:16]: b[:f.max_len] for a, b in list(v.items())[:16] if isinstance(b, str)}
        return bad()
    if t == "list":
        if not isinstance(v, list):
            return bad()
        out = []
        for i, el in enumerate(v[:MAX_LIST]):
            if isinstance(f.item, dict):
                cleaned, sub = validate(el, f.item, f"{path}[{i}]")
                issues += sub
                out.append(cleaned)
            elif isinstance(f.item, Field):
                out.append(_field(el, f.item, f"{path}[{i}]", issues))
            else:
                out.append(el)
        return out
    if t == "map":
        if not isinstance(v, dict):
            return bad()
        return {str(k)[:64]: _field(x, f.item, f"{path}.{k}", issues) for k, x in list(v.items())[:MAX_LIST]
                if isinstance(f.item, Field)}
    return bad()


def get_path(data: dict, path: str) -> Any:
    cur: Any = data
    for part in path.split("."):
        cur = cur[part]
    return cur


def set_path(data: dict, path: str, value: Any) -> None:
    parts = path.split(".")
    cur = data
    for part in parts[:-1]:
        cur = cur[part]
    cur[parts[-1]] = value
