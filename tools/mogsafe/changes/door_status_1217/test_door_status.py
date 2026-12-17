#!/usr/bin/env python3
"""
Checks the door NPCs of data/zones/*/npcs.yaml that npcs.yaml gives no status, and the rule by
which the map server loads them, against retail (snapshots/door_states.json and door_looks.json;
queries.toml says how they were read).

Retail's status byte (0x00E offset 0x20, the low byte of Flags1) is a set of flags: bit 1 is
HideFlag. npcs.yaml's status is that byte, so no status line (Disappear, kDefaultStatus in
src/map/data/datasets/zones/npcs/dataset.cpp) is 2, HideFlag. The client then draws no name over
the entity and leaves it off the compass and out of targeting; for a door, whose look binds it to
the zone's own door model, it still opens and closes the door by the animation byte (0x1F).

Retail sends 77 of these doors with HideFlag in every capture that holds them (Quicksand Caves'
holes in the sand in 82 captures, Western Adoulin's _6sb in 474). LSB also reads Disappear as "not
in the world" (SpawnNPCs, CNpcEntity::PostTick, hideNPC, battlefield cleanup), so none of them
reached a client. The map server now keeps the two apart: a door loaded with Disappear is put in
the world with status Normal and a HideFlag of its own (CNpcEntity::setLoadedStatus), which
entity_update.cpp adds to the byte, and Disappear keeps LSB's meaning, so hiding such a door at
runtime despawns it and showing it spawns it again (src/test/tests/npc_hide_flag_tests.cpp).

The holes in the sand had been given status normal (d0ef02458c) to make LSB spawn them; that sent
them without HideFlag, which retail never does, so they are back to no status line. The two
Temenos doors NPC[324] and NPC[326] are the only ones retail sends without HideFlag, so they carry
status normal. The Achieve Masters of Kuftal Tunnel and The Eldieme Necropolis [S] are no doors in
retail but a model (SubKind 0, model 50) with HideFlag at (0, 0, 0), as their 279 namesakes in
npcs.yaml are given; like those, with no status, they stay out of LSB's world, because the load
rule covers doors only.

Every door this puts in the world is checked for its look, its animation and its entity_flags
against retail.

    python3 -I tools/mogsafe/changes/door_status_1217/test_door_status.py
"""

import re
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.changes.zone_visuals_1217.test_zone_visuals import script_visuals  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

ENTRY = re.compile(r"^  (\d+):\n((?:(?: {4,}.*)?\n)*?)(?=^  \d+:|\Z)", re.M)

# The NPCs whose retail entity is a model (SubKind 0), not a door: the Achieve Masters.
MODEL_IN_RETAIL = {17490273, 17494627}

# The two doors retail sends without HideFlag: Temenos NPC[324] and NPC[326].
SHOWN_IN_RETAIL = {16929275, 16929277}

# Bastok Markets [S] _6lc: npcs.yaml has it twice at the same spot, 17134145 (status normal) and
# 17134235 (dummy_door). Retail sends 17134235 with HideFlag under its own id (yQEMNiImShG- and
# one other capture); the entities at that spot without HideFlag (17134144 and 17134145, numbered
# so before the ids moved) are the other one.
SAME_SPOT_AS_ANOTHER = {17134235}

# Flags1 bits 8 to 31, which an NPC's entity_flags fill (entity_update.cpp writes them as a uint32
# at 0x21; the bitfield flags1_t there names them). Each is (first bit, width, name).
FLAGS1_FROM_ENTITY_FLAGS = [
    (8, 1, "CliPosInitFlag"), (9, 2, "GraphSize"), (11, 1, "LfgFlag"), (12, 1, "AnonymousFlag"),
    (13, 1, "YellFlag"), (14, 1, "AwayFlag"), (15, 1, "Gender"), (16, 1, "PlayOnelineFlag"),
    (17, 1, "LinkShellFlag"), (18, 1, "LinkDeadFlag"), (19, 1, "TargetOffFlag"),
    (20, 1, "TalkUcoffFlag"), (21, 1, "unknown_2_5"), (22, 1, "unknown_2_6"),
    (23, 1, "unknown_2_7"), (24, 3, "GmLevel"), (27, 1, "HackMove"), (28, 1, "unknown_3_4"),
    (29, 1, "InvisFlag"), (30, 1, "TurnFlag"), (31, 1, "BazaarFlag"),
]
FLAGS1_NAMES = {name for _, _, name in FLAGS1_FROM_ENTITY_FLAGS}


def animations():
    """data/enums/animation.yaml: name to value (none 0, open_door 8, close_door 9)."""
    values = {}
    for line in (REPO / "data/enums/animation.yaml").read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s+([\w_]+):\s+(\d+)\s*$", line)
        if match:
            values[match.group(1)] = int(match.group(2))
    return values


def npcs():
    """{id: {"zone", "type", "model", "status", "animation", "entity_flags"}} of every NPC."""
    found = {}
    for path in sorted((REPO / "data/zones").glob("*/npcs.yaml")):
        text = path.read_text(encoding="utf-8")
        for match in ENTRY.finditer(text):
            body = match.group(2)

            def field(name, indent):
                value = re.search(rf"^{' ' * indent}{name}:\s+(\S+)\s*$", body, re.M)
                return value.group(1) if value else None

            found[int(match.group(1))] = {
                "zone": path.parent.name,
                "script": field("script", 4),
                "type": field("type", 8),
                "model": field("model", 8),
                "status": field("status", 4),
                "animation": field("animation", 6),
                "entity_flags": field("entity_flags", 6),
            }
    return found


def flag_names(entity_flags):
    """The Flags1 names an NPC's entity_flags sets, as Mogsafe writes them ("Flags1.<name>=<value>")."""
    names = set()
    for first, width, name in FLAGS1_FROM_ENTITY_FLAGS:
        value = (int(entity_flags or 0) << 8 >> first) & ((1 << width) - 1)
        if value:
            names.add(f"Flags1.{name}={value}")
    return names


def by_lsb_id(query):
    rows = defaultdict(list)
    for row in Change(HERE).load(query).records():
        rows[row["lsb_id"]].append(row)
    return rows


def own_rows(rows, lsb_id):
    """
    The rows of the door itself: those under the LSB id when there are any (an id at (0, 0, 0) is
    matched by id alone, and SAME_SPOT_AS_ANOTHER shares its spot), without the rows with no
    animation, a state before the entity's first general update.
    """
    own = [row for row in rows if row["rid"] == lsb_id]
    return [row for row in (own or rows) if row["animations"]]


def retail_hidden(rows, lsb_id):
    """Whether retail sends the door with HideFlag: {True}, {False}, or both if it varied."""
    return {bool(row["hide"]) for row in own_rows(rows, lsb_id)}


def retail_look(rows, lsb_id):
    """
    The look retail sends the NPC with in the most captures, (SubKind, model id), and the rows of
    that look. SubKind None is a door's look (Mogsafe has no SubKind for it).
    """
    captures = Counter()
    for row in own_rows(rows, lsb_id):
        captures[(row["sub_kind"], row["model_id"])] += len(row["capture_ids"])
    look = captures.most_common(1)[0][0]
    return look, [row for row in own_rows(rows, lsb_id) if (row["sub_kind"], row["model_id"]) == look]


class DoorStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.npcs = npcs()
        cls.states = by_lsb_id("door_states")
        cls.looks = by_lsb_id("door_looks")
        cls.animations = animations()

    def spawned_doors(self):
        """The doors this change puts in a client's world: every door of the evidence but the models."""
        return sorted(set(self.states) - MODEL_IN_RETAIL)

    def test_every_door_without_status_checked(self):
        """Every door that npcs.yaml leaves at Disappear is one this evidence covers."""
        unchecked = sorted(
            npc_id for npc_id, npc in self.npcs.items()
            if npc["type"] == "door" and npc["status"] is None and npc_id not in self.states
        )
        self.assertEqual(unchecked, [])

    def test_evidence(self):
        self.assertEqual(len(self.states), 81)
        self.assertEqual(set(self.looks), set(self.states))
        hidden = {npc_id for npc_id, rows in self.states.items() if retail_hidden(rows, npc_id) == {True}}
        shown = {npc_id for npc_id, rows in self.states.items() if retail_hidden(rows, npc_id) == {False}}
        self.assertEqual(len(hidden), 79)
        self.assertEqual(shown, SHOWN_IN_RETAIL)
        models = {npc_id for npc_id, rows in self.looks.items() if retail_look(rows, npc_id)[0] != (None, None)}
        self.assertEqual(models, MODEL_IN_RETAIL)
        spot = self.states[17134235]
        self.assertEqual({(row["rid"], row["hide"]) for row in spot}, {(17134144, 0), (17134145, 0), (17134235, 1)})
        self.assertEqual(self.npcs[17134145]["status"], "normal")

    def test_status_and_look_as_retail(self):
        """
        A door with HideFlag has no status line; one without it, status normal. A model keeps
        retail's model and no status, as the other NPCs of its name.
        """
        for npc_id, rows in sorted(self.states.items()):
            npc = self.npcs[npc_id]
            with self.subTest(npc=npc_id, zone=npc["zone"]):
                (sub_kind, model_id), _ = retail_look(self.looks[npc_id], npc_id)
                expected = None if retail_hidden(rows, npc_id) == {True} else "normal"
                self.assertEqual(npc["status"], expected)
                if sub_kind is None:
                    self.assertEqual(npc["type"], "door")
                else:
                    self.assertEqual((sub_kind, npc["type"], npc["model"]), (0, "standard", str(model_id)))
                    namesakes = Counter(
                        (other["type"], other["model"], other["status"])
                        for other in self.npcs.values() if other["script"] == npc["script"]
                    )
                    self.assertEqual(namesakes.most_common(1)[0][0], ("standard", str(model_id), None))

    def test_spawned_doors_animation_and_flags_as_retail(self):
        """
        Each door put in the world starts in an animation retail sends it in, and its entity_flags
        set the Flags1 bits that retail sends, no more and no fewer (HideFlag is the status).
        """
        for npc_id in self.spawned_doors():
            npc = self.npcs[npc_id]
            with self.subTest(npc=npc_id, zone=npc["zone"]):
                _, rows = retail_look(self.looks[npc_id], npc_id)
                seen = set().union(*(row["animations"] for row in rows))
                self.assertIn(self.animations[npc["animation"] or "none"], seen)
                retail_flags = {
                    frozenset(flag for flag in row["flags"] if flag.split("=")[0].removeprefix("Flags1.") in FLAGS1_NAMES)
                    for row in rows
                }
                self.assertEqual(retail_flags, {frozenset(flag_names(npc["entity_flags"]))})

    def test_server_loads_hidden_doors(self):
        """
        zoneutils::InsertNPCs hands npcs.yaml's status to CNpcEntity::setLoadedStatus once the look
        is set. What follows from it, HideFlag in the packets, and the despawn and spawn when the
        door is hidden and shown at runtime, src/test/tests/npc_hide_flag_tests.cpp runs.
        """
        loader = (REPO / "src/map/utils/zoneutils.cpp").read_text(encoding="utf-8")
        body = loader.split("PNpc->look = look_t(entry.Look.data());\n", 1)[1]
        self.assertTrue(body.lstrip().startswith("PNpc->setLoadedStatus(entry.Status);"))
        self.assertNotIn("PNpc->status  = entry.Status;", loader)

    def test_harness_spawns_hidden_doors(self):
        """
        The harness of ../zone_visuals_1217 follows the same rule: the hole _5sm, a door with no
        status line, is sent its visual and its animations (near:/npc:, not unspawned:).
        """
        found = script_visuals({"208:area:34": "scripts/zones/Quicksand_Caves/Zone.lua"})
        self.assertEqual(
            [entity for _, entity, *_ in found["208:area:34"]],
            ["near:17629729", "npc:17629729", "npc:17629729"],
        )


if __name__ == "__main__":
    unittest.main()
