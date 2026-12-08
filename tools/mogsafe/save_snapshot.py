#!/usr/bin/env python3
"""
Save one Mogsafe query tool result as a snapshot of a change.

Usage: python3 -I tools/mogsafe/save_snapshot.py <change dir> <query name>
           [--page N] [--input FILE] --version <file or JSON>

  The query tool's output comes on stdin, or from --input (the file Claude Code saves
  an oversized tool result to). --version takes the output of VERSION_SQL (see
  refresh.py's plan) or of the versions tool, as a file path or as the JSON itself.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.mogsafe.common import MogsafeError, run_cli  # noqa: E402
from tools.mogsafe.snapshot import (
    Change,
    parse_tool_result,
    parse_version,
)  # noqa: E402


def read_arg_or_file(value):
    if value.lstrip().startswith("{"):
        return value
    try:
        return Path(value).read_text()
    except OSError as exc:
        raise MogsafeError(f"--version: {exc}") from exc


def main(argv):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("change_dir")
    parser.add_argument("query")
    parser.add_argument("--page", type=int, default=0)
    parser.add_argument("--input", help="file holding the tool output (default: stdin)")
    parser.add_argument(
        "--version",
        required=True,
        help="VERSION_SQL or versions tool output: file or JSON",
    )
    args = parser.parse_args(argv)

    change = Change(args.change_dir)
    text = Path(args.input).read_text() if args.input else sys.stdin.read()
    result = parse_tool_result(text, args.input or "stdin")
    version = parse_version(read_arg_or_file(args.version))
    snapshot = change.save_result(args.query, result, version, page=args.page)

    path = change.snapshot_path(args.query)
    state = (
        "complete"
        if snapshot.complete
        else f"incomplete, save page {len(snapshot.pages)} next"
    )
    print(f"{path}: {len(snapshot.rows)} rows, {state}")
    if snapshot.version_changed_between_pages:
        print(
            "warning: captures came in between pages (mogsafe_version differs), so rows at page "
            "boundaries can be missing or repeated; save again from page 0 if that matters",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    run_cli(main)
