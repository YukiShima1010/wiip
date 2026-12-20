"""`wiip` コマンド: 常駐プロセスの操作と、常駐不要の救済。"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time

from . import __version__
from .ipc import client, protocol

EXIT_OK, EXIT_ERROR, EXIT_NOT_RUNNING, EXIT_USAGE = 0, 1, 2, 3


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):
        self.print_usage(sys.stderr)
        print(f"wiip: error: {message}", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="wiip-cli", description="wiip — Windows window manager")
    p.add_argument("--version", action="version", version=f"wiip {__version__}")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("start", help="start the resident app (detached)")
    for name in ("status", "pause", "resume", "quit", "settings", "hello", "reload", "rescue"):
        sub.add_parser(name)
    ls = sub.add_parser("list", help="list actions|keybinds|windows|screens")
    ls.add_argument("kind", choices=protocol.LIST_KINDS)
    ls.add_argument("--json", action="store_true")
    run = sub.add_parser("run", help="run an action")
    run.add_argument("action")
    run.add_argument("--window-id", type=int)
    run.add_argument("--screen-id", type=int)
    url = sub.add_parser("url", help="handle a wiip:// URL")
    url.add_argument("url")
    return p


def _call(cmd: str, args: dict | None = None) -> tuple[int, object]:
    try:
        resp = client.request(cmd, args)
    except client.NotRunning:
        print("wiip is not running (start it with: wiip start)", file=sys.stderr)
        return EXIT_NOT_RUNNING, None
    if not resp.get("ok"):
        e = resp.get("error", {})
        print(f"wiip: {e.get('code', 'error')}: {e.get('message', '')}", file=sys.stderr)
        return EXIT_ERROR, None
    return EXIT_OK, resp.get("result")


def _print_list(kind: str, rows, as_json: bool) -> None:
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    for r in rows:
        if kind == "actions":
            print(f"{r['id']:<28} {r['group']:<12} {r['label']}")
        elif kind == "windows":
            print(f"{r['id']:<10} {r['exe']:<24} {r['title']}")
        elif kind == "screens":
            print(f"{r['id']}  {'primary ' if r['primary'] else '        '}{r['rect']}  x{r['scale']:.2f}")
        else:
            print(f"{r['action']:<24} {'+'.join(r['keys'])}{'  (trigger)' if r.get('with_trigger') else ''}")


def cmd_start() -> int:
    if client.is_running():
        print("wiip is already running")
        return EXIT_OK
    from . import launch
    flags = 0x00000008 | 0x00000200      # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(launch.app_argv("--background"),
                     creationflags=flags, close_fds=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        time.sleep(0.25)
        if client.is_running():
            print("wiip started")
            return EXIT_OK
    print("wiip did not start in time (see logs)", file=sys.stderr)
    return EXIT_ERROR


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    c = args.cmd
    if c is None:
        build_parser().print_help()
        return EXIT_USAGE
    if c == "start":
        return cmd_start()
    if c == "rescue":
        try:        # 常駐が動いていれば本人に頼む。無ければ stash.json を直接読んで戻す
            resp = client.request("unstash_all")
            if resp.get("ok"):
                print("asked the running app to restore all stashed windows")
                return EXIT_OK
        except client.NotRunning:
            pass
        from .features import stash_store
        n = stash_store.rescue()
        print(f"restored {n} window(s)")
        return EXIT_OK
    if c == "url":
        req = protocol.parse_url(args.url)
        if req is None:
            print("wiip: rejected URL", file=sys.stderr)
            return EXIT_USAGE
        code, _ = _call(req["cmd"], req["args"])
        return code
    if c == "list":
        code, res = _call("list", {"kind": args.kind})
        if code == EXIT_OK:
            _print_list(args.kind, res, args.json)
        return code
    if c == "run":
        a: dict = {"action": args.action}
        if args.window_id is not None:
            a["window_id"] = args.window_id
        if args.screen_id is not None:
            a["screen_id"] = args.screen_id
        return _call("run", a)[0]
    if c == "status":
        code, res = _call("status")
        if code == EXIT_OK:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        return code
    cmd = {"settings": "show_settings", "hello": "show_hello"}.get(c, c)
    return _call(cmd)[0]


if __name__ == "__main__":
    raise SystemExit(main())
