"""アクション名・ユーザー定義名（i18n_str）の表示用文字列。"""
from __future__ import annotations


def i18n_str(value, lang: str, fallback: str = "") -> str:
    """文字列、または {言語コード: 文字列} から、現在の言語に合う表示名を選ぶ。"""
    if isinstance(value, str):
        return value or fallback
    if isinstance(value, dict):
        return value.get(lang) or value.get("en") or next((v for v in value.values() if isinstance(v, str) and v), fallback)
    return fallback


def cycle_name(i18n, c: dict) -> str:
    """サイクルの表示名。既定のサイクルで名前が初期値のままなら、現在の言語の訳（action.cycle.<id>）を使う。"""
    from ..config.defaults import DEFAULT_CYCLES
    default = next((d["name"] for d in DEFAULT_CYCLES if d["id"] == c.get("id")), None)
    if default is not None and c.get("name") == default:
        key = f"action.cycle.{c['id']}"
        text = i18n.t(key)
        if text != key:
            return text
    return i18n_str(c.get("name"), i18n.code, c.get("id", ""))


def action_label(i18n, config, action_id: str | None) -> str:
    """ユーザー定義（custom:/cycle:）は設定内の名前、内蔵は i18n。"""
    if not action_id:
        return ""
    if action_id.startswith("custom:"):
        for c in config.get("custom_actions"):
            if c["id"] == action_id[7:]:
                return i18n_str(c["name"], i18n.code, c["id"])
    elif action_id.startswith("cycle:"):
        for c in config.get("features.cycle.cycles"):
            if c["id"] == action_id[6:]:
                return cycle_name(i18n, c)
    key = "action." + action_id.replace(":", ".")
    text = i18n.t(key)
    return text if text != key else action_id
