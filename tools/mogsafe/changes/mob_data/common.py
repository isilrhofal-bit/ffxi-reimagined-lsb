"""
Rules and helpers shared by the mob data changes made from Mogsafe's gaps table.

Each kind lives in its own directory beside this file (level, respawn, hp, ...) with:

  queries.toml, snapshots/, citations.list   as tools/mogsafe/README.md describes
  gen.py      reads only the snapshots and the tree, writes the edits through MobsYaml
              and SqlFile, and writes changed.csv and unchanged.csv
  check.py    defines check() -> list of problems: each changed value in the tree must
              equal the value it derives from the snapshots on its own

Run every kind's check with `python3 -I tools/mogsafe/changes/mob_data/check_all.py`.

The exceptions every kind leaves unchanged, and lists in unchanged.csv:

  instance      zone type instanced: the mobs come from sql/mob_pools.sql and the
                instance's Lua sets them up (Assault, Salvage, Nyzul, ...)
  dynamis       zone type dynamis: Dynamis Lua spawns and sets up the mobs, and the
                Divergence zones are era content
  era           Abyssea, Walk of Echoes, Outer Ra'Kaznar [U]: values in retail come from
                era bonuses and level scaling, not from the mob
  battlefield   template type battlefield or event, or a battlefield zone (a zone.yaml with
                no type and a scripts/battlefields/<zone> folder, Limbus, Einherjar):
                battlefield, mission and quest mobs whose setup comes from Lua
"""

import csv
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402

CHANGES_DIR = Path(__file__).resolve().parent
ZONES_DIR = ROOT / "data" / "zones"

ERA_PREFIXES = ("abyssea_", "walk_of_echoes", "outer_rakaznar_u")
LUA_BATTLE_ZONES = {"apollyon", "temenos", "hazhalm_testing_grounds"}


def norm(name):
    """A name with case and everything but letters and digits dropped: script folders
    are CamelCase with hyphens (Abyssea-Altepa), data/zones folders are snake case."""
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


BATTLEFIELD_DIRS = {norm(p.name) for p in (ROOT / "scripts" / "battlefields").iterdir()}

_zone_folders = None
_scripts = None
_zone_types = {}
_docs = {}


def zone_folders():
    """{zone id: folder under data/zones}, from data/enums/zone.yaml."""
    global _zone_folders
    if _zone_folders is None:
        _zone_folders = {}
        in_values = False
        for line in (ROOT / "data" / "enums" / "zone.yaml").read_text().splitlines():
            if line.startswith("values:"):
                in_values = True
                continue
            match = re.match(r"^  ([a-z0-9_]+):\s+(\d+)", line)
            if in_values and match:
                _zone_folders[int(match[2])] = match[1]
    return _zone_folders


def zone_folder(zone_id):
    return zone_folders().get(int(zone_id))


def spawn_zone(spawn_id):
    """The zone id inside an entity id 0x01ZZZIII."""
    return (int(spawn_id) >> 12) & 0xFFF


def zone_type(folder):
    """The zone's type list from its zone.yaml, as text ('' when it gives none)."""
    if folder not in _zone_types:
        path = ZONES_DIR / folder / "zone.yaml"
        value = ""
        if path.exists():
            for line in path.read_text().splitlines():
                if line.startswith("type:"):
                    value = line.split(":", 1)[1].strip()
                    break
        _zone_types[folder] = value
    return _zone_types[folder]


def zone_exception(folder):
    """(category, reason) when every mob of the zone stays unchanged, else None."""
    if folder is None:
        return ("moved", "zone id not in data/enums/zone.yaml")
    kind = zone_type(folder)
    if "instanced" in kind:
        return ("instance", "instanced zone: sql/mob_pools.sql and instance Lua set the mobs up")
    if "dynamis" in kind:
        return ("dynamis", "Dynamis zone: Dynamis Lua spawns and sets up the mobs")
    if folder.startswith(ERA_PREFIXES):
        return ("era", "era content: retail values come from era bonuses and level scaling")
    if folder in LUA_BATTLE_ZONES or (norm(folder) in BATTLEFIELD_DIRS and not kind):
        return ("battlefield", "battlefield zone: Lua sets the battles up")
    return None


def mob_script(folder, name):
    """
    The path of scripts/zones/<Zone>/mobs/<name>.lua for a data/zones folder, or None.
    Zone folders and script names are matched case-insensitively (norm for the zone,
    lower case for the file name), since the script tree is CamelCase.
    """
    global _scripts
    if _scripts is None:
        _scripts = {}
        for path in (ROOT / "scripts" / "zones").glob("*/mobs/*.lua"):
            _scripts[(norm(path.parents[1].name), path.stem.lower())] = path
    return _scripts.get((norm(folder), str(name).strip("'\"").lower()))


def mob_scripts_text(folder, names):
    """The text of every existing mob script among names, joined."""
    texts = []
    for name in sorted(set(names)):
        path = mob_script(folder, name)
        if path is not None:
            texts.append(path.read_text(errors="replace"))
    return "\n".join(texts)


def mobs_yaml(folder):
    """The zone's mobs.yaml, one MobsYaml per file for the whole run (edits accumulate)."""
    path = ZONES_DIR / folder / "mobs.yaml"
    if path not in _docs:
        _docs[path] = MobsYaml.from_file(path)
    return _docs[path]


def save_all():
    """Save every mobs.yaml opened through mobs_yaml(); return the changed paths."""
    changed = []
    for path, doc in _docs.items():
        if doc.text() != path.read_text():
            doc.save()
            changed.append(path)
    return changed


def template_of(folder, spawn_id):
    """The template a spawn uses, or None."""
    value = mobs_yaml(folder).get(int(spawn_id), ["template"])
    return value.strip("'\"") if value else None


def template_exception(folder, subject):
    """(category, reason) when the template's type marks Lua-set-up content, else None."""
    try:
        value = mobs_yaml(folder).get(subject, ["type"]) or ""
    except Exception:
        return ("moved", f"no template {subject} in data/zones/{folder}/mobs.yaml")
    types = set(re.findall(r"[a-z_]+", value))
    if types & {"battlefield", "event"}:
        return ("battlefield", f"template type {value}: setup comes from Lua")
    return None


def exception_for(zone_id, subject):
    """The zone or template exception for a gap row, or None when it may be changed."""
    folder = zone_folder(zone_id)
    found = zone_exception(folder)
    if found:
        return found
    return template_exception(folder, subject)


def wilson(successes, trials, z=1.96):
    """The 95% Wilson score interval (low, high) of a proportion."""
    if trials <= 0:
        return (0.0, 1.0)
    p = successes / trials
    denom = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denom
    half = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def write_csv(path, header, rows):
    """Write rows as CSV (the csv module's default dialect), one row per line."""
    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow([str(value).replace("\n", " ") for value in row])


def read_csv(path):
    """The rows of a CSV written by write_csv, as dicts."""
    with open(path, newline="") as handle:
        return list(csv.DictReader(handle))


def _region(sql, header, end):
    """(start, stop) item indexes of the fork block region, stop inclusive, or None."""
    lines = [item if isinstance(item, str) else None for item in sql.items]
    if header + "\n" not in lines:
        if end + "\n" in lines:
            raise ValueError(f"{sql.path}: '{end}' without '{header}'")
        return None
    start = lines.index(header + "\n")
    stop = lines.index(end + "\n", start)
    # the blank line written before the header belongs to the region
    if start > 0 and lines[start - 1] == "\n":
        start -= 1
    return start, stop


def block_rows(sql, table, header, end):
    """The rows inside the fork block region (the lists a generator made)."""
    found = _region(sql, header, end)
    if found is None:
        return []
    start, stop = found
    return [item for item in sql.items[start : stop + 1] if hasattr(item, "table") and item.table == table]


def write_block(sql, table, header, end, lists):
    """
    Replace the fork block region of an SQL file with lists, a list of
    (title, [(values, comment), ...]). The region holds only what a generator wrote: a
    blank line, the header, each list as a blank line, '-- <title>' and its rows, then
    the end line. It goes after the table's last row and the comment lines that follow
    it (blank lines between them included), such as a section's closing comment.
    Nothing outside the region changes.
    """
    found = _region(sql, header, end)
    if found is not None:
        start, stop = found
        del sql.items[start : stop + 1]
    if not lists:
        return
    rows = sql.rows(table)
    anchor = rows[-1]
    at = sql.items.index(anchor) + 1
    scan = at
    while scan < len(sql.items) and isinstance(sql.items[scan], str) and (
        not sql.items[scan].strip() or sql.items[scan].startswith("--")
    ):
        scan += 1
        if sql.items[scan - 1].startswith("--"):
            at = scan
    region = ["\n", header + "\n"]
    for title, members in lists:
        region += ["\n", f"-- {title}\n"]
        for values, comment in members:
            new = sql.insert(table, values, after=anchor, comment=comment)
            sql.items.remove(new)
            region.append(new)
    region.append(end + "\n")
    sql.items[at:at] = region


_species_mods = None


def species_mob_mods(species):
    """
    The mob_mods a species inherits from data/ecosystems.yaml, ecosystem then family then
    species, the later overriding: {mod name: value text}. Read by indentation, since the
    file is plain nested mappings (ecosystems.<eco>.families.<family>.species.<species>).
    """
    global _species_mods
    if _species_mods is None:
        _species_mods = {}
        own = {}  # node path tuple -> {mod: value}
        stack = []  # (indent, key)
        for line in (ROOT / "data" / "ecosystems.yaml").read_text().splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or stripped.startswith("- "):
                continue
            match = re.match(r"^(\s*)([A-Za-z0-9_'\-]+):\s*(.*?)\s*(#.*)?$", line)
            if not match:
                continue
            indent, key, value = len(match[1]), match[2], match[3]
            while stack and stack[-1][0] >= indent:
                stack.pop()
            keys = [k for _, k in stack]
            if len(keys) >= 2 and keys[-2:] == ["attributes", "mob_mods"] and value:
                node = tuple(keys[:-2])
                own.setdefault(node, {})[key] = value
            if not value:
                stack.append((indent, key))
        # every species node: ecosystems, eco, families, fam, species, sp
        nodes = set()
        stack = []
        for line in (ROOT / "data" / "ecosystems.yaml").read_text().splitlines():
            match = re.match(r"^(\s*)([A-Za-z0-9_'\-]+):\s*$", line)
            if not match:
                continue
            indent, key = len(match[1]), match[2]
            while stack and stack[-1][0] >= indent:
                stack.pop()
            stack.append((indent, key))
            keys = tuple(k for _, k in stack)
            if len(keys) == 6 and keys[0] == "ecosystems" and keys[2] == "families" and keys[4] == "species":
                nodes.add(keys)
        for node in nodes:
            merged = {}
            for depth in (2, 4, 6):
                merged.update(own.get(node[:depth], {}))
            _species_mods[node[5]] = merged
    return _species_mods.get(species, {})


def allocate_ids(count, first, last, taken):
    """count ids from first to last in order, skipping taken; raises when they run out."""
    ids = []
    candidate = first
    while len(ids) < count:
        if candidate > last:
            raise ValueError(f"the block {first} to {last} has no room for {count} new ids")
        if candidate not in taken:
            ids.append(candidate)
        candidate += 1
    return ids
