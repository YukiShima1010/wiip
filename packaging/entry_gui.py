"""wiip.exe (windowed) entry point.

`wiip.exe`                -> the resident app
`wiip.exe <cli-command>`  -> the CLI without a console window (used by the wiip:// URL handler)
"""
import sys

from wiip.launch import CLI_COMMANDS

if len(sys.argv) > 1 and (sys.argv[1] in CLI_COMMANDS or sys.argv[1] in ("-h", "--help", "--version")):
    from wiip.cli import main as cli_main
    raise SystemExit(cli_main(sys.argv[1:]))

from wiip.app import main  # noqa: E402

raise SystemExit(main(sys.argv))
