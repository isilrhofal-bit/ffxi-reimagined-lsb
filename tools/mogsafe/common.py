"""Types shared by the Mogsafe tool modules."""

import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[1]


class MogsafeError(Exception):
    """A problem the caller has to fix: the message says what and how."""


class Raw(str):
    """
    A value written exactly as given, for a case the value renderers do not cover,
    such as a float with a fixed number of decimals or an SQL expression.
    """


def run_cli(main):
    """Run a CLI main(argv), printing a MogsafeError as one line and exiting 1."""
    try:
        sys.exit(main(sys.argv[1:]))
    except MogsafeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
