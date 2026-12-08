#!/usr/bin/env python3
"""
List the queries of a change whose snapshots are missing or stale, with the SQL to run
through the Mogsafe MCP tool and the save_snapshot.py command for each.

Usage: python3 -I tools/mogsafe/refresh.py <change dir> [--all]
  --all : list every query, fresh ones too (to re-run them all)

Exit status: 0 when every snapshot is fresh, 3 when some are listed as stale or missing.
A generator's own --refresh flag prints Change(<dir>).refresh_plan(), the same text.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.mogsafe.common import run_cli  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402


def main(argv):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("change_dir")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args(argv)
    change = Change(args.change_dir)
    print(change.refresh_plan(include_fresh=args.all), end="")
    stale = any(problem for _, problem, _ in change.status())
    return 3 if stale else 0


if __name__ == "__main__":
    run_cli(main)
