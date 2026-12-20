"""内蔵 8 言語のロケールの整合性（キー・プレースホルダ・形式・自動判定・フォント）。"""
from __future__ import annotations

import json
import re

import pytest

from wiip import paths
from wiip.i18n import i18n
from wiip.ui import style

LOCALES = paths.resource_dir() / "locales"
CODES = ["ja", "en", "zh-CN", "es", "de", "fr", "ko", "pt-BR"]
NAMES = {"ja": "日本語", "en": "English", "zh-CN": "简体中文", "es": "Español", "de": "Deutsch", "fr": "Français",
         "ko": "한국어", "pt-BR": "Português (Brasil)"}
_PH = re.compile(r"\{(\w+)\}")


def _load(code: str) -> dict[str, str]:
    r = i18n.load_locale(LOCALES / f"{code}.json")
    assert r is not None, code
    assert r[0]["code"] == code
    return r[1]


def test_exactly_the_builtin_locales():
    assert sorted(p.stem for p in LOCALES.glob("*.json")) == sorted(CODES)


@pytest.mark.parametrize("code", CODES)
def test_meta(code):
    raw = json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8"))
    want = {"code": code, "name": NAMES[code], "schema_version": 1}
    if code not in ("ja", "en"):
        want["machine_translated"] = True      # 6 言語はエージェント訳（誤りの可能性を言語ページに注記）
    assert raw["meta"] == want


@pytest.mark.parametrize("code", [c for c in CODES if c != "en"])
def test_same_keys_as_english(code):
    en, other = _load("en"), _load(code)
    assert set(other) - set(en) == set(), "extra keys"
    assert set(en) - set(other) == set(), "missing keys"


@pytest.mark.parametrize("code", [c for c in CODES if c != "en"])
def test_same_placeholders_as_english(code):
    en, other = _load("en"), _load(code)
    for k, v in en.items():
        assert sorted(_PH.findall(other[k])) == sorted(_PH.findall(v)), (code, k, other[k])


@pytest.mark.parametrize("code", CODES)
def test_no_empty_or_markup(code):
    for k, v in _load(code).items():
        if k == "tray.tooltip":
            continue
        assert v.strip(), (code, k)
        assert "<" not in v and ">" not in v.replace("->", ""), (code, k)


@pytest.mark.parametrize("code", [c for c in CODES if c not in ("en",)])
def test_translated_not_just_copied(code):
    """訳し忘れ（英語のまま）を拾う。短い記号やブランド名は同じでよい。"""
    en, other = _load("en"), _load(code)
    # P7 以降の新しいキーは、翻訳までの間は英語のまま入れる方針（architecture §20.5）
    pending = ("key.", "help.", "demo.", "try.", "hello.try.", "settings.window_blur_hint", "language.mt_note")
    same = [k for k, v in en.items() if other[k] == v and len(v) > 12 and not k.startswith(pending)]
    assert len(same) <= 6, (code, same)


@pytest.mark.parametrize("langid,code", [
    (0x0411, "ja"), (0x0409, "en"), (0x0809, "en"), (0x0804, "zh-CN"), (0x1004, "zh-CN"), (0x0404, "en"),
    (0x0C04, "en"), (0x0C0A, "es"), (0x080A, "es"), (0x0407, "de"), (0x0C07, "de"), (0x040C, "fr"),
    (0x0C0C, "fr"), (0x0412, "ko"), (0x0416, "pt-BR"), (0x0816, "pt-BR"), (0x0419, "en"), (0x0000, "en"),
])
def test_system_language_mapping(langid, code):
    assert i18n.language_for_langid(langid) == code


def test_font_order_per_language():
    assert style.font_families("zh-CN")[2] == "Microsoft YaHei UI"
    assert style.font_families("ko")[2] == "Malgun Gothic"
    assert style.font_families("ja")[2] == "Yu Gothic UI"
    # 簡体字のとき日本語フォントが中国語フォントより前に来ない
    fz = style.font_families("zh-CN")
    assert fz.index("Microsoft YaHei UI") < fz.index("Yu Gothic UI")
    assert len(set(fz)) == len(fz)
    assert style.font_stack("en").startswith('"Segoe UI Variable Text"')


def test_default_cycle_names_follow_language():
    from wiip.config.defaults import DEFAULT_CYCLES
    from wiip.i18n.labels import cycle_name

    class _I:
        def __init__(self, code, table):
            self.code, self.table = code, table

        def t(self, key):
            return self.table.get(key, key)

    de = _I("de", _load("de"))
    left = dict(DEFAULT_CYCLES[0])
    assert cycle_name(de, left) == "Zyklus links"
    renamed = dict(left, name={"ja": "左", "en": "Mine", "de": "Meins"})
    assert cycle_name(de, renamed) == "Meins"
    assert cycle_name(_I("ko", _load("ko")), renamed) == "Mine"      # 無い言語は英語
