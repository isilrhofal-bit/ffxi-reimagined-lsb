#!/usr/bin/env python3
"""
Checks the status of door NPCs in data/zones/*/npcs.yaml, and the rule by which the map server
sends a door, against retail (snapshots/door_states.json, queries.toml says how it was read).

Retail's status byte (0x00E offset 0x20, the low byte of Flags1) is a set of flags: bit 1 is
HideFlag. LSB writes the NPC's status into that byte as it is (src/map/packets/entity_update.cpp),
so its status 2, Disappear, goes out as HideFlag. The client then draws no name over the entity
and leaves it off the compass and out of targeting; for a door, whose look binds it to the zone's
own door model, it still opens and closes the door by the animation byte (0x1F).

Retail sends door NPCs with HideFlag: 78 of the 81 doors checked here, in every capture that holds
them (Quicksand Caves' holes in the sand in 82 captures, Western Adoulin's _6sb in 474). LSB's
npcs.yaml gives them no status line, which decodes to Disappear (kDefaultStatus,
src/map/data/datasets/zones/npcs/dataset.cpp), the same byte. But LSB also reads Disappear as
"not in the world": SpawnNPCs spawned only Normal and Update NPCs (src/map/zone_entities.cpp) and
CNpcEntity::PostTick sent no update for a Disappear NPC, so none of these doors reached a client,
and no client saw one open. A door with Disappear is now spawned and updated like any other
(CNpcEntity::isHiddenDoor), and goes out with HideFlag as retail sends it.

The holes in the sand had been given status normal (d0ef02458c) to make LSB spawn them; that sent
them without HideFlag, which retail never does, so they are back to no status line. The two
Temenos doors NPC[324] and NPC[326] are the only ones retail sends without HideFlag, so they
carry status normal.

    python3 -I tools/mogsafe/changes/door_status_1217/test_door_status.py
"""

import re
import sys
import unittest
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.changes.zone_visuals_1217.test_zone_visuals import script_visuals  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

ENTRY = re.compile(r"^  (\d+):\n((?:(?: {4,}.*)?\n)*?)(?=^  \d+:|\Z)", re.M)

# Doors whose retail entity is a model (SubKind 0), not a door, in every capture: the Achieve
# Masters of Kuftal Tunnel and The Eldieme Necropolis [S], at (0, 0, 0) with HideFlag. npcs.yaml
# gives them a door look; their status is checked like the others.
MODEL_IN_RETAIL = {17490273, 17494627}

# The two doors retail sends without HideFlag: Temenos NPC[324] and NPC[326].
SHOWN_IN_RETAIL = {16929275, 16929277}

# Bastok Markets [S] _6lc: npcs.yaml has it twice at the same spot, 17134145 (status normal) and
# 17134235 (dummy_door). Retail sends 17134235 with HideFlag under its own id (yQEMNiImShG- and
# one other capture); the entities at that spot without HideFlag (17134144 and 17134145, numbered
# so before the ids moved) are the other one.
SAME_SPOT_AS_ANOTHER = {17134235}


def npcs():
    """{id: {"zone", "door", "status"}} for every NPC of data/zones/*/npcs.yaml."""
    found = {}
    for path in sorted((REPO / "data/zones").glob("*/npcs.yaml")):
        text = path.read_text(encoding="utf-8")
        for match in ENTRY.finditer(text):
            body = match.group(2)
            status = re.search(r"^    status:\s+(\S+)", body, re.M)
            found[int(match.group(1))] = {
                "zone": path.parent.name,
                "door": re.search(r"^        type:\s+door\s*$", body, re.M) is not None,
                "status": status.group(1) if status else None,
            }
    return found


def retail_states():
    """{LSB id: rows of door_states}: each row one retail entity matched to it and one state."""
    rows = defaultdict(list)
    for row in Change(HERE).load("door_states").records():
        rows[row["lsb_id"]].append(row)
    return rows


def retail_hidden(rows, lsb_id):
    """
    Whether retail sends the door with HideFlag. Rows under the LSB id itself are the door when
    there are any (an id at (0, 0, 0) is matched by id alone, and SAME_SPOT_AS_ANOTHER shares its
    spot); rows without an animation are a state before the entity's first general update.
    """
    own = [row for row in rows if row["rid"] == lsb_id]
    chosen = [row for row in (own or rows) if row["animations"]]
    return {bool(row["hide"]) for row in chosen}


class DoorStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.npcs = npcs()
        cls.retail = retail_states()

    def test_every_door_without_status_checked(self):
        """Every door that npcs.yaml leaves at Disappear is one this evidence covers."""
        unchecked = sorted(
            npc_id for npc_id, npc in self.npcs.items()
            if npc["door"] and npc["status"] is None and npc_id not in self.retail
        )
        self.assertEqual(unchecked, [])

    def test_evidence(self):
        self.assertEqual(len(self.retail), 81)
        hidden = {npc_id for npc_id, rows in self.retail.items() if retail_hidden(rows, npc_id) == {True}}
        shown = {npc_id for npc_id, rows in self.retail.items() if retail_hidden(rows, npc_id) == {False}}
        self.assertEqual(len(hidden), 79)
        self.assertEqual(shown, SHOWN_IN_RETAIL)
        models = {
            npc_id for npc_id, rows in self.retail.items()
            if {row["sub_kind"] for row in rows} == {0}
        }
        self.assertEqual(models, MODEL_IN_RETAIL)
        spot = self.retail[17134235]
        self.assertEqual({(row["rid"], row["hide"]) for row in spot}, {(17134144, 0), (17134145, 0), (17134235, 1)})
        self.assertEqual(self.npcs[17134145]["status"], "normal")

    def test_status_as_retail(self):
        """HideFlag is status 2, Disappear: no status line. No HideFlag is status normal."""
        for npc_id, rows in sorted(self.retail.items()):
            with self.subTest(npc=npc_id, zone=self.npcs[npc_id]["zone"]):
                self.assertTrue(self.npcs[npc_id]["door"])
                expected = None if retail_hidden(rows, npc_id) == {True} else "normal"
                self.assertEqual(self.npcs[npc_id]["status"], expected)

    def test_server_sends_hidden_doors(self):
        """
        The map server spawns a door with Disappear for characters in range and sends its updates.
        No test here runs the map server, so this reads the two places that decide it.
        """
        entity = (REPO / "src/map/entities/npc_entity.cpp").read_text(encoding="utf-8")
        rule = entity.split("auto CNpcEntity::isHiddenDoor() const -> bool\n{", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("status == xi::Status::Disappear && look.size == MODEL_DOOR", rule)

        tick = entity.split("void CNpcEntity::PostTick()\n{", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("(status != xi::Status::Disappear || isHiddenDoor())", tick)

        zone = (REPO / "src/map/zone_entities.cpp").read_text(encoding="utf-8")
        spawn = zone.split("void CZoneEntities::SpawnNPCs(CCharEntity* PChar)\n{", 1)[1].split("\n}\n", 1)[0]
        self.assertIn(
            "PEntity->status == xi::Status::Normal || PEntity->status == xi::Status::Update ||\n"
            "                                       static_cast<CNpcEntity*>(PEntity)->isHiddenDoor()",
            spawn,
        )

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
