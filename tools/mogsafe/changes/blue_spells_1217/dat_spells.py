#!/usr/bin/env python3
"""
Writes dat_spells.json: the retail client's own record of every blue magic spell (ids 512 to
767), read from the retail DAT files with xi-tools' readers. The test reads only the JSON, so
it runs without a game install.

    python3 -I tools/mogsafe/changes/blue_spells_1217/dat_spells.py <xi-tools src dir> <FINAL FANTASY XI dir>

- ROM/118/114.DAT, section mgc_: the spell record (xi.menu.xi_menu_table.read_fields, which
  decodes the per-record rotation): element (0 fire ... 7 dark, 15 none), target bits (1 self,
  32 enemy), magic skill (43 blue magic), MP, cast and recast time (in quarter seconds; written
  here in ms) and the blue mage level. Three bytes the reader does not name are written raw:
  0x45 (Windower's resources call it range), 0x46 (area size) and 0x47 (area kind; xim's
  SpellListSection reads 0x46 and 0x47 as aoeSize and aoeType).
- ROM/181/73.DAT and 75.DAT: the English name and help text (xi.common.xi_dmsg).
"""

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    sys.path.insert(0, sys.argv[1])
    from xi.common import xi_dmsg as D
    from xi.menu import xi_menu_table as M

    root = Path(sys.argv[2])
    files = [M.MENU_DAT, "ROM/181/73.DAT", "ROM/181/75.DAT"]
    menu = M.parse((root / M.MENU_DAT).read_bytes())
    names = [D.get_text(b, 0) for b in D.parse((root / files[1]).read_bytes()).blocks]
    helps = [D.get_text(b, 0) for b in D.parse((root / files[2]).read_bytes()).blocks]

    spells = {}
    for spell_id in range(512, 768):
        record = M.record_at(menu, "spell", spell_id)
        if record is None or M.is_empty(record):
            continue
        fields = M.read_fields("spell", record)
        if fields["kind"] != 6:  # 6: blue magic
            continue
        spells[str(spell_id)] = {
            "name": names[spell_id],
            "help": helps[spell_id],
            "element": fields["element"],
            "targets": fields["targets"],
            "skill": fields["skill"],
            "mp": fields["mp"],
            "cast_ms": fields["cast"] * 250,
            "recast_ms": fields["recast"] * 250,
            "blu_level": fields["levels"].get("BLU"),
            "byte_45": record[0x45],
            "byte_46": record[0x46],
            "byte_47": record[0x47],
        }

    out = {
        "source": {f: hashlib.sha256((root / f).read_bytes()).hexdigest() for f in files},
        "spells": spells,
    }
    (HERE / "dat_spells.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(spells)} blue magic spells")


if __name__ == "__main__":
    main()
