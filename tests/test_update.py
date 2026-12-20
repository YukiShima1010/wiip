"""更新のお知らせ（architecture §20.11a）。通信はしない（fetch を差し替える）。"""
from __future__ import annotations

import json

import sys

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from wiip.update import github, version
from wiip.update.checker import UpdateChecker

@pytest.fixture
def app():
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    a = WiipApp(qa, no_hello=True)
    a.errors = []
    sys.excepthook = lambda t, v, tb: a.errors.append(v)
    yield a
    a.shutdown()
    assert not a.errors, a.errors


PAGE = "https://github.com/YukiShima1010/wiip/releases/tag/v1.1.0"


def _body(tag="v1.1.0", url=PAGE, **kw) -> bytes:
    return json.dumps({"tag_name": tag, "html_url": url, **kw}).encode()


# ---- 版の比較 ----
@pytest.mark.parametrize("remote,local,want", [
    ("1.0.1", "1.0.0", True), ("v1.1.0", "1.0.0", True), ("1.0.0", "1.0.0rc1", True),
    ("1.0.0", "1.0.0", False), ("0.9.0", "1.0.0", False), ("1.1.0rc1", "1.0.0", False),
    ("garbage", "1.0.0", False), ("1.0.0", "garbage", False), ("1.10.0", "1.9.9", True),
])
def test_is_newer(remote, local, want):
    assert version.is_newer(remote, local) is want


def test_parse_order():
    assert version.parse("1.0.0rc1") < version.parse("1.0.0rc2") < version.parse("1.0.0")
    assert version.parse(None) is None and version.parse("1.0") is None


# ---- GitHub の応答の検証 ----
def test_parse_release_ok():
    r = github.parse_release(_body())
    assert r == github.Release("1.1.0", PAGE)


@pytest.mark.parametrize("data", [b"", _body(prerelease=True), _body(draft=True)])
def test_parse_release_none(data):
    assert github.parse_release(data) is None


@pytest.mark.parametrize("data", [
    b"not json", b"[]", b'{"tag_name": 1}', _body(url="https://evil.example/releases/x"),
    _body(url="https://github.com/other/repo/releases/tag/v9"), _body(tag="v" + "9" * 100),
])
def test_parse_release_bad(data):
    with pytest.raises(github.UpdateError):
        github.parse_release(data)


# ---- チェッカー ----
def _wait(ck, n=200):
    import time
    for _ in range(n):
        QCoreApplication.processEvents()
        if ck.state not in ("idle", "checking"):
            return
        time.sleep(0.01)
    raise AssertionError("update check did not finish")


def _checker(app, body=None, exc=None):
    def fetch(_url):
        if exc:
            raise exc
        return body
    return UpdateChecker(app.config, fetch=fetch, parent=app)


def test_checker_available_notifies_once(app):
    ck = _checker(app, _body("v9.0.0", "https://github.com/YukiShima1010/wiip/releases/tag/v9.0.0"))
    got = []
    ck.notify.connect(got.append)
    ck.check(); _wait(ck)
    assert ck.state == "available" and ck.visible().version == "9.0.0" and got == ["9.0.0"]
    ck.check(); _wait(ck)
    assert got == ["9.0.0"]                                # 同じ版では 2 回目を出さない


def test_checker_skip_hides(app):
    ck = _checker(app, _body("v9.0.0", "https://github.com/YukiShima1010/wiip/releases/tag/v9.0.0"))
    ck.check(); _wait(ck)
    ck.skip()
    assert ck.visible() is None and app.config.get("update.skip_version") == "9.0.0"


def test_checker_latest_and_errors(app):
    ck = _checker(app, _body("v0.0.1"))
    ck.check(); _wait(ck)
    assert ck.state == "latest" and ck.visible() is None
    ck = _checker(app, exc=github.UpdateError("offline"))
    ck.check(); _wait(ck)
    assert ck.state == "failed"
    ck = _checker(app, exc=RuntimeError("boom"))               # 想定外の例外でも落ちない
    ck.check(); _wait(ck)
    assert ck.state == "failed"


def test_auto_check_respects_setting(app):
    ck = _checker(app, exc=AssertionError("must not fetch"))
    app.config.set("update.check", False)
    ck._auto()
    assert ck.state == "idle"                                   # 設定が OFF なら通信しない


def test_tray_and_settings_follow(app):
    app.update.release = github.Release("9.0.0", PAGE)
    app.update.state = "available"
    app._sync_update()
    assert app.tray.a_update.isVisible()
    assert "9.0.0" in app.tray.a_update.text()
    app.tray.set_update(None)
    assert not app.tray.a_update.isVisible()


def test_defaults():
    from wiip.config.defaults import CONFIG_SCHEMA
    from wiip.config.schema import defaults
    d = defaults(CONFIG_SCHEMA)
    assert d["update"]["check"] is True and d["window"]["transparency"] == pytest.approx(0.05)


def test_migrate_v2_to_v3_transparency():
    from wiip.config.migrate import migrate
    new, _ = migrate({"schema_version": 2, "window": {"transparency": 0.5}})
    assert new["window"]["transparency"] == pytest.approx(0.05)
    keep, _ = migrate({"schema_version": 2, "window": {"transparency": 0.3}})
    assert keep["window"]["transparency"] == pytest.approx(0.3)      # 自分で変えた値は残す
