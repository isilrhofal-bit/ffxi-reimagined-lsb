#!/usr/bin/env python3
"""
Citations for a change made from Mogsafe data.

Usage:
  python3 -I tools/mogsafe/cite.py citations <change dir>
      write <change dir>/citations.list from the snapshots; commit it with the change
  python3 -I tools/mogsafe/cite.py trailer <change dir> --message <file>
      print the commit message in <file> with the Mogsafe-Captures: trailer added to its
      last paragraph, beside Co-Authored-By and Claude-Session; commit with
      `git commit -F` from that output. Git reads only the last paragraph as trailers: a
      Mogsafe-Captures: line with a blank line after it is not a trailer, and changes-line,
      lsb-update.sh and the MOGSAFE.md check do not see it.
  python3 -I tools/mogsafe/cite.py trailer <change dir>
      print the trailer line alone; it goes in the last paragraph, with no blank line
      between it and Co-Authored-By and Claude-Session
  python3 -I tools/mogsafe/cite.py changes-line <change dir> --commit <rev> --what <text> [--write]
      print the MOGSAFE.md Changes line for the committed change, or with --write add it
      to MOGSAFE.md (newest first); commit that in a follow-up commit
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.mogsafe import citations  # noqa: E402
from tools.mogsafe.common import REPO_ROOT, run_cli  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402


def main(argv):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("citations").add_argument("change_dir")
    trailer = sub.add_parser("trailer")
    trailer.add_argument("change_dir")
    trailer.add_argument(
        "--message", help="a commit message file: print it with the trailer in its last paragraph"
    )
    line = sub.add_parser("changes-line")
    line.add_argument("change_dir")
    line.add_argument("--commit", required=True, help="the commit that made the change")
    line.add_argument("--what", required=True, help="what it changed, one line")
    line.add_argument("--write", action="store_true", help="add the line to MOGSAFE.md")
    args = parser.parse_args(argv)

    change = Change(args.change_dir)
    if args.command == "citations":
        ids = citations.write_citations(change)
        print(f"{change.dir / citations.CITATION_FILE}: {len(ids)} captures")
    elif args.command == "trailer":
        line = citations.trailer(change)
        if args.message:
            message = Path(args.message).read_text()
            sys.stdout.write(citations.message_with_trailer(message, line))
        else:
            print(line)
    else:
        text = citations.changes_line(change, args.commit, args.what)
        if args.write:
            path = REPO_ROOT / "MOGSAFE.md"
            path.write_text(citations.add_changes_line(path.read_text(), text))
            print(f"{path}: added {text}")
        else:
            print(text)
    return 0


if __name__ == "__main__":
    run_cli(main)
