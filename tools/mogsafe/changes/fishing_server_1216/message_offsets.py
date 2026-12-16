#!/usr/bin/env python3
"""
FISHING_MESSAGE_OFFSET of every zone in sql/fishing_zone.sql, read from the client's English
dialog DATs (read only), into message_offsets.json; with --write, the offset is added to each
zone's IDs.lua that lacks it.

The offset is the dialog entry "You can't fish here." that the fishing block starts with: the next
three entries must be "You can't fish without a rod...", "...without bait..." and "...at the
moment.", as fishingutils.h's FISHMESSAGEOFFSET_NOROD, _NOBAIT and _CANNOTFISH_MOMENT expect.
A zone's dialog DAT is file id zone + 6420, or zone + 85335 from zone 256; the file id resolves
through each ROM's VTABLE and FTABLE, the highest ROM that claims it winning.

    python3 -I tools/mogsafe/changes/fishing_server_1216/message_offsets.py <game folder> [--write]
"""

import json
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
OUT = HERE / "message_offsets.json"
BLOCK = (
    "You can't fish here.",
    "You can't fish without a rod",
    "You can't fish without bait",
    "You can't fish at the moment",
)
ENTRY = re.compile(r"^( +)(\w+)( +)= (\d+),", re.M)


def file_table(install: Path) -> dict:
    table = {}
    folders = [("", "VTABLE.DAT", "FTABLE.DAT")]
    folders += [(f"ROM{n}/", f"VTABLE{n}.DAT", f"FTABLE{n}.DAT") for n in range(2, 20)]
    for folder, vtable, ftable in folders:
        rom = "ROM" if not folder else folder.rstrip("/")
        vpath = install / folder / vtable
        if not vpath.exists():
            continue
        claims = vpath.read_bytes()
        places = (install / folder / ftable).read_bytes()
        for fid, claimed in enumerate(claims):
            if claimed:
                packed = struct.unpack_from("<H", places, 2 * fid)[0]
                table[fid] = f"{rom}/{packed >> 7}/{packed & 0x7F}"
    return table


def dialog(path: Path) -> list:
    data = path.read_bytes()
    if struct.unpack_from("<I", data, 0)[0] != 0x10000000 + len(data) - 4:
        return []
    first = struct.unpack_from("<I", data, 4)[0] ^ 0x80808080
    offsets = [struct.unpack_from("<I", data, 4 + 4 * i)[0] ^ 0x80808080 for i in range(first // 4)]
    ends = sorted(set(offsets) | {len(data) - 4})
    following = dict(zip(ends, ends[1:]))
    return [bytes(b ^ 0x80 for b in data[4 + o : 4 + following.get(o, o)]) for o in offsets]


def text(entry: bytes) -> str:
    return re.sub(rb"[\x00-\x1f\x7f]", b"", entry).decode("latin-1")


def zone_names() -> dict:
    names = {}
    for line in (REPO / "sql/zone_settings.sql").read_text().splitlines():
        m = re.match(r"INSERT INTO `zone_settings` VALUES \((\d+),'[^']*',\d+,'([^']*)'\)", line)
        if m:
            names[int(m[1])] = m[2]
    return names


def ids_offset(ids: Path):
    m = re.search(r"FISHING_MESSAGE_OFFSET\s*=\s*(\d+)", ids.read_text())
    return int(m[1]) if m else None


def read(install: Path) -> list:
    table = file_table(install)
    names = zone_names()
    zones = sorted(int(z) for z in re.findall(r"INSERT INTO `fishing_zone` VALUES \((\d+),", (REPO / "sql/fishing_zone.sql").read_text()))
    rows = []
    for zone in zones:
        fid = zone + (6420 if zone < 256 else 85335)
        dat = table.get(fid)
        entries = dialog(install / f"{dat}.DAT") if dat else []
        found = [
            i
            for i in range(len(entries) - len(BLOCK))
            if all(text(entries[i + k]).startswith(BLOCK[k]) for k in range(len(BLOCK)))
        ]
        if len(found) > 1:
            raise SystemExit(f"zone {zone}: the fishing block appears {len(found)} times in {dat}")
        if found:
            rows.append({"zone": zone, "name": names[zone], "file_id": fid, "dat": f"{dat}.DAT", "offset": found[0]})
    return rows


def insert(ids: Path, offset: int) -> None:
    """Add the line to the text table, in numeric order, aligned as the table is."""
    source = ids.read_text()
    start = source.index("    text =\n    {\n")
    end = source.index("\n    },\n", start)
    entries = list(ENTRY.finditer(source, start, end))
    width = max([len(m[2]) for m in entries] + [len("FISHING_MESSAGE_OFFSET")])
    line = f"        {'FISHING_MESSAGE_OFFSET'.ljust(width)} = {offset}, -- You can't fish here.\n"
    if entries and max(len(m[2]) for m in entries) < width:
        # The new name is the longest: realign the table
        for m in reversed(entries):
            source = source[: m.start(3)] + " " * (width - len(m[2]) + 1) + source[m.end(3) :]
        end = source.index("\n    },\n", start)
        entries = list(ENTRY.finditer(source, start, end))
    after = [m for m in entries if int(m[4]) > offset]
    at = source.rfind("\n", 0, after[0].start()) + 1 if after else end + 1
    ids.write_text(source[:at] + line + source[at:])


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    rows = read(Path(sys.argv[1]))
    OUT.write_text("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n")
    print(f"{OUT}: {len(rows)} zones")
    if "--write" in sys.argv:
        for r in rows:
            ids = REPO / "scripts/zones" / r["name"] / "IDs.lua"
            current = ids_offset(ids)
            if current is None:
                insert(ids, r["offset"])
                print(f"{ids.relative_to(REPO)}: FISHING_MESSAGE_OFFSET = {r['offset']}")
            elif current != r["offset"]:
                print(f"{ids.relative_to(REPO)}: has {current}, the DAT gives {r['offset']}; left as it is")


if __name__ == "__main__":
    main()
