#!/usr/bin/env python3
"""
Save one Mogsafe query tool result as a snapshot of a change, or as its next page.

Usage: python3 -I tools/mogsafe/save_snapshot.py <change dir> <query name> [--input FILE]

  The query tool's output comes on stdin, or from --input (the file Claude Code saves
  an oversized tool result to). The result must come from the SQL refresh.py prints: that
  SQL returns the archive state and a hash of itself with the rows, and the hash says
  which page the result is.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.mogsafe.common import MogsafeError, run_cli  # noqa: E402
from tools.mogsafe.snapshot import Change, parse_tool_result  # noqa: E402


def main(argv):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("change_dir")
    parser.add_argument("query")
    parser.add_argument("--input", help="file holding the tool output (default: stdin)")
    args = parser.parse_args(argv)

    change = Change(args.change_dir)
    if args.input:
        try:
            text = Path(args.input).read_text()
        except (OSError, UnicodeDecodeError) as exc:
            raise MogsafeError(f"--input: cannot read {args.input} ({exc})") from exc
    else:
        text = sys.stdin.read()
    result = parse_tool_result(text, args.input or "stdin")
    snapshot = change.save_result(args.query, result)

    path = change.snapshot_path(args.query)
    state = (
        "complete"
        if snapshot.complete
        else f"incomplete, save page {len(snapshot.pages)} next (refresh.py prints its SQL)"
    )
    print(f"{path}: {len(snapshot.rows)} rows, {state}")
    if snapshot.version_changed_between_pages:
        print(
            "warning: captures came in between pages (the pages' mogsafe_version differ), so rows "
            "at page boundaries can be missing or repeated; save again from page 0 if that matters",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    run_cli(main)
