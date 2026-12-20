import json

import pytest

from wiip.config.defaults import CONFIG_SCHEMA
from wiip.config.migrate import TooNew, migrate
from wiip.config.schema import defaults, validate
from wiip.core.actions import BUILTIN
from wiip.i18n import i18n
from wiip.theme.io import ImportError_, parse_theme
from wiip.theme.model import clean_theme
from wiip import paths


def test_defaults_roundtrip():
    d = defaults(CONFIG_SCHEMA)
    clean, issues = validate(d, CONFIG_SCHEMA)
    assert clean == d and not issues


def test_validate_clamps_and_drops():
    clean, issues = validate({"layout": {"outer_padding": 9999, "bogus": 1}, "x": 1,
                              "general": {"language": 5}}, CONFIG_SCHEMA)
    assert clean["layout"]["outer_padding"] == 200
    assert clean["general"]["language"] == "system"
    assert "bogus" not in clean["layout"] and "x" not in clean
    assert len(issues) >= 3


def test_migrate_v0():
    out, old = migrate({"general": {"language": "ja"}})
    assert old == 0 and out["schema_version"] == 3 and out["general"]["language"] == "ja"
    with pytest.raises(TooNew):
        migrate({"schema_version": 99})


def test_migration_does_not_mutate_input():
    src = {"general": {"language": "ja"}}
    migrate(src)
    assert "schema_version" not in src


def test_builtin_themes_valid_and_stable():
    d = paths.resource_dir() / "themes"
    files = list(d.glob("*.json"))
    assert len(files) == 7
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        clean, issues = clean_theme(data)
        assert clean == data, f.name
        assert not issues, (f.name, issues)


def test_theme_import_rejections():
    with pytest.raises(ImportError_):
        parse_theme(b"x" * 70000)
    with pytest.raises(ImportError_):
        parse_theme(b"not json")
    with pytest.raises(ImportError_):
        parse_theme(b"[1]")
    deep = b'{"a":' * 20 + b"1" + b"}" * 20
    with pytest.raises(ImportError_):
        parse_theme(deep)
    with pytest.raises(ImportError_) as e:
        parse_theme(b'{"schema_version": 99}')
    assert e.value.code == "too_new"


def test_theme_import_clamps_and_strips():
    t, issues = parse_theme(json.dumps({"id": "x", "glass": {"blur_radius": 9999}, "evil": "calc()"}).encode())
    assert t["glass"]["blur_radius"] == 64 and "evil" not in t and issues


def test_locales_same_keys_and_actions_covered():
    ja = i18n.load_locale(paths.resource_dir() / "locales" / "ja.json")[1]
    en = i18n.load_locale(paths.resource_dir() / "locales" / "en.json")[1]
    assert set(ja) == set(en)
    for a in BUILTIN.values():
        assert a.label_key in en, a.label_key
    assert all(v for v in ja.values())


def test_i18n_fallback_and_params(qapp_less=None):
    from PySide6.QtWidgets import QApplication as QCoreApplication
    QCoreApplication.instance() or QCoreApplication([])
    t = i18n.I18n()
    t.set_language("ja")
    assert t.t("menu.theme") == "テーマ"
    assert t.t("no.such.key") == "no.such.key"
    t._tables["en"]["x.p"] = "hi {name} {missing}"
    assert t.t("x.p", name="A") == "hi A {missing}"
    t.set_language("zz")
    assert t.code == "en"
