"""GitHub の最新リリースを調べる。送るのは通常の HTTPS 要求だけ（識別子・利用状況は送らない）。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable

from .. import REPO_URL, __version__

API_URL = "https://api.github.com/repos/YukiShima1010/wiip/releases/latest"
PAGE_PREFIX = REPO_URL + "/releases"
MAX_BYTES = 1_000_000
TIMEOUT = 10


class UpdateError(Exception):
    """確認に失敗した（オフライン・API 制限・壊れた応答など）。"""


@dataclass(frozen=True)
class Release:
    version: str       # "1.1.0"（先頭の v は除く）
    url: str           # リリースページ（PAGE_PREFIX 配下に限る）


def _fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"wiip/{__version__}", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            if not r.geturl().startswith("https://api.github.com/"):
                raise UpdateError("unexpected redirect")
            data = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return b""            # まだリリースがない
        raise UpdateError(f"HTTP {e.code}") from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise UpdateError(str(e)) from e
    if len(data) > MAX_BYTES:
        raise UpdateError("response too large")
    return data


def parse_release(data: bytes) -> Release | None:
    """応答を検証して Release にする。リリースなし（空）・下書き・プレリリースは None。壊れていたら UpdateError。"""
    if not data:
        return None
    try:
        d = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise UpdateError("bad json") from e
    if not isinstance(d, dict):
        raise UpdateError("bad json")
    tag, url = d.get("tag_name"), d.get("html_url")
    if not isinstance(tag, str) or not isinstance(url, str) or len(tag) > 40 or len(url) > 300:
        raise UpdateError("bad fields")
    if d.get("draft") is True or d.get("prerelease") is True:
        return None
    if not url.startswith(PAGE_PREFIX + "/"):
        raise UpdateError("unexpected url")          # 固定のリリースページ以外は開かない
    return Release(tag.lstrip("v"), url)


def latest(fetch: Callable[[str], bytes] | None = None) -> Release | None:
    return parse_release((fetch or _fetch)(API_URL))
