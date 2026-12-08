#!/usr/bin/env python3
"""
Run every mob data kind's check: each value a kind changed must equal the value its
snapshots give. Each <kind>/check.py defines check() -> list of problem strings.

    python3 -I tools/mogsafe/changes/mob_data/check_all.py [kind ...]

Exits 1 when a check reports a problem.
"""

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(argv):
    kinds = argv or sorted(p.parent.name for p in HERE.glob("*/check.py"))
    failed = False
    for kind in kinds:
        path = HERE / kind / "check.py"
        spec = importlib.util.spec_from_file_location(f"mob_data_check_{kind}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        problems, checked = module.check()
        status = "ok" if not problems else f"{len(problems)} problems"
        print(f"{kind}: {checked} changed values checked, {status}")
        for problem in problems[:50]:
            print(f"  {problem}")
        failed = failed or bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
