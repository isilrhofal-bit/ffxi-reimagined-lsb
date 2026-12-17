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

npc-left-1217 (snapshots npc_looks and same_spot) covers what door-status-1217 left:

Bastok Markets [S] _6lc. npcs.yaml has it twice at (88.740, -21.698, 6.900): 17134145 (status
normal) and 17134235 (no status line, so door-status-1217 put it in the world with HideFlag). In 35
of 37 captures retail sends one entity there, 17134145 (17134144 before the ids moved), without
HideFlag. 17134235 comes only in BGALAi-zVUIa and yQEMNiImShG-, with HideFlag, in the same burst as
the whole cutscene cast around it (17134219 to 17134241, Klara, Volker, Zeid and others), every one
with HideFlag; npcs.yaml gives that cast cutscene_only, and now 17134235 too, so LSB sends the one
door retail sends.

NPCs whose animation is a door's (open_door, close_door) but whose look is not a door: 64, 44 with
no status line. A door's 0x00E carries SubKind 2 and the door's name at 0x34, and Mogsafe leaves
SubKind NULL for it (decoded from the captures: yQEMNiImShG- 55552 and 55842 "_6lc", DKcMm5O9wKql
5430 "_j19", 12162 "_12c", VNPE1bQcbvi8 1363195 "_260"). Retail settles them in four groups:
- DOORS_IN_RETAIL (18): retail sends a door with the NPC's name, so npcs.yaml now gives them the
  door look and door_id (the first four bytes of the name); the hidden one (_260) keeps no status
  line and goes into the world with HideFlag, the rest are sent without it, as status normal.
- MODELS_IN_RETAIL (22): retail sends the model; all but Apollyon's Exit with animation 0, so the
  door animation is gone, and their entity_flags carry retail's Flags1 bits.
- NOT_SENT_IN_RETAIL (15): no capture holds them; at their spot retail sends only the door that
  npcs.yaml has beside them. They stay out of the world, and Bhaflau Thickets _1g2 16990627 (status
  normal, model 52, sent as a second NPC beside the door 16990631) is now out of it too.
- NO_EVIDENCE (9): no capture holds them; they stay as they are.

Same spot: for every spot where npcs.yaml puts two or more NPCs of one name in one zone into the
world, LSB sends no more entities there than retail does in one capture.

What the server loads: zoneutils::InsertNPCs skips an instanced zone (zone.yaml type instanced),
whose NPCs instance_loader.cpp builds from the npc_list rows (sql/npc_list.sql) that
instance_entities lists. NpcLooks compares that row for an NPC of such a zone (the Dormant
Ramparts of Bhaflau Remnants, Ajido-Marujido of Nyzul Isle) and checks that npcs.yaml, which still
gives GetTableOfIDs its ids, agrees with it. A Dormant Rampart loaded with TargetOffFlag must clear
it where a script wakes it (setStatus normal), as retail sends it targetable once awake.

inst-doors-1217 (snapshots instance_npcs, instance_door_flags, zone_hidden_npcs) brings the rule to
instanced zones. instance_loader.cpp had set the status straight from npc_list, so the one instance
door with Disappear, Zhayolm Remnants _21j, stayed out of the world; it now calls setLoadedStatus
once the look is set, as zoneutils::InsertNPCs does. Of every door of an instanced zone in npc_list,
retail sends six with HideFlag in its newest captures and the rest without it. Data that
contradicted it: Arrapago Remnants _22j (status normal, TargetOffFlag missing, in no instance),
The Ashu Talif _1o3 (status normal, in no instance) and Nyzul Isle _250 (cutscene_only, in one of
the two instances whose visits hold it; retail sends it with HideFlag and SleepFlag, and the shown
entity at its spot in older captures is _k5y under the older numbering). Each hidden door is tied
to an instance by the zone visits that hold it (snapshot instance_door_visits): a visit belongs to
the instance whose cast it holds (INSTANCE_CASTS), and an instance loads the door exactly when one
of its visits holds it hidden. Rala Waterways [U] _77x and _77y stay in no instance: no visit holds
the cast of Behind the Sluices, LSB's only instance in that zone. The Moogles of Sih Gates and Moh
Gates and Rala Waterways NPC[12d] that retail sends hidden are at (0, 0, 0), as npcs.yaml leaves
them; Bastok Markets [S] _6lg is sent without HideFlag wherever retail sends it.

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

# npc-left-1217. Retail sends these NPCs, which npcs.yaml gave a model and a door animation, as a door
# (SubKind 2) with their own name: Attohwa Chasm _07m, Temenos _j19 to _j1e, Apollyon _12b, _12c,
# _12f, _12g, _12h, _12j and _12k, Aht Urhgan Whitegate _260, Alzadaal Undersea Ruins _k5y,
# Meriphataud Mountains [S] _2r9 and Yorcia Weald _peh.
DOORS_IN_RETAIL = {
    16806326, 16929326, 16929327, 16929328, 16929329, 16929330, 16929331, 16933555, 16933556,
    16933557, 16933558, 16933559, 16933560, 16933561, 16982627, 17072361, 17175409, 17855000,
}

# Retail sends these as a model (SubKind 0) by their own id: Apollyon's Exit, the Dormant Ramparts
# of Bhaflau Remnants, Ajido-Marujido in Nyzul Isle, Rala Waterways' NPC[12d] (a Moogle, model 82),
# and the Moogles of Marjami Ravine, Sih Gates and Moh Gates.
MODELS_IN_RETAIL = {
    16933562, 17084688, 17084689, 17084690, 17093446, 17834289, *range(17867165, 17867173),
    17875352, 17875353, 17875354, 17875355, 17879428, 17879429, 17879430, 17879431,
}

# No capture holds these; at each spot retail sends only a door, which npcs.yaml has there as
# another NPC: the Moogles of Apollyon, Alzadaal Undersea Ruins _200 and _201, Bhaflau Thickets
# _1g0, _1g1 and _1g2 (16990627), and Wajaom Woodlands _1f0, _1f1 and _1f2.
NOT_SENT_IN_RETAIL = {
    *range(16933535, 16933542), 17072300, 17072301, 16990625, 16990626, 16990627, 16986643, 16986644,
    16986645,
}

# No capture holds these: Sih Gates and Moh Gates Moogles four to eight, and the fourth Dormant
# Rampart. They keep their door animation, which retail does not settle.
NO_EVIDENCE = {17875356, 17875357, 17875358, 17875359, 17879432, 17879433, 17879434, 17879435, 17084691}

DOOR_ANIMATIONS = {"open_door", "close_door"}

# inst-doors-1217: the doors of instanced zones that retail sends with HideFlag in its newest
# captures: The Ashu Talif _1o3, Zhayolm Remnants _21j, Arrapago Remnants _22j, Nyzul Isle _250 and
# Rala Waterways [U] _77x and _77y.
HIDDEN_INSTANCE_DOORS = {17023067, 17076969, 17080994, 17093423, 17838388, 17838389}

# Of those, the ones no instance loads, with the reason: Rala Waterways [U] has one LSB instance,
# Behind the Sluices (25900, which loads no NPC at all), and no zone visit holds its cast, so whether
# retail sends the two doors there is not known.
HIDDEN_DOORS_IN_NO_INSTANCE = {17838388, 17838389}

# The monsters by which a zone visit (Mogsafe's names, cut to 15 characters without spaces) is one
# LSB instance's content: its cast. The Black Coffin 6000 is fought against Gessho, Against All Odds
# 6001 against Gowam and Yazquhl. Zhayolm Remnants 7300 and Arrapago Remnants 7400 are the only LSB
# instances of their zones, and their casts are their own mobs (mob_spawn_points through
# instance_entities). Nyzul Isle: Path of Darkness 7700 Amnaf; Nashmeira's Plea 7701 Raubahn or
# Razfahd; Waking the Colossus 7702 Alexander without either of those, or an Alexander Image. Rala
# Waterways [U]: Behind the Sluices 25900 The Keeper, Mistdagger, The Briars (Arciela fights in other
# content of that zone too). A visit that holds the casts of two instances is left out.
INSTANCE_CASTS = {
    6000: {"Gessho"},
    6001: {"Gowam", "Yazquhl"},
    7700: {"Amnaf"},
    7701: {"Raubahn", "Razfahd"},
    7702: {"AlexanderImage"},
    25900: {"TheKeeper", "Mistdagger", "TheBriars"},
}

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
        """
        The doors this change puts in a client's world: every door of the evidence but the models and
        17134235, which retail sends only with the cutscene cast around it (NpcLooks).
        """
        return sorted(set(self.states) - MODEL_IN_RETAIL - SAME_SPOT_AS_ANOTHER)

    def test_every_door_without_status_checked(self):
        """Every door that npcs.yaml leaves at Disappear is one this evidence covers."""
        unchecked = sorted(
            npc_id for npc_id, npc in self.npcs.items()
            if npc["type"] == "door" and npc["status"] is None and npc_id not in self.states
            and npc_id not in DOORS_IN_RETAIL and npc_id not in HIDDEN_INSTANCE_DOORS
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
            if npc_id in SAME_SPOT_AS_ANOTHER:
                continue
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



def statuses():
    """data/enums/status.yaml: value to name (0 normal, 2 disappear, 6 cutscene_only)."""
    values = {}
    for line in (REPO / "data/enums/status.yaml").read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s+([\w_]+):\s+(\d+)\s*$", line)
        if match:
            values[int(match.group(2))] = match.group(1)
    return values


def instanced_zones():
    """The zone folders whose zone.yaml types them instanced: zoneutils::InsertNPCs skips them."""
    return {
        path.parent.name for path in (REPO / "data/zones").glob("*/zone.yaml")
        if re.search(r"^type:\s*\[[^\]]*\binstanced\b", path.read_text(encoding="utf-8"), re.M)
    }


NPC_LIST_ROW = re.compile(
    r"^INSERT INTO `npc_list` VALUES \((\d+),'((?:[^'\\]|\\.)*)','(?:[^'\\]|\\.)*',"
    r"(\d+),(-?[\d.]+),(-?[\d.]+),(-?[\d.]+),(\d+),(\d+),(\d+),(\d+),(\d+),(\d+),(\d+),(\d+),0x([0-9A-Fa-f]{40}),",
    re.M,
)


def npc_list():
    """
    {id: {"script", "look_size", "model", "animation", "status", "entity_flags", "pos"}} of
    sql/npc_list.sql, as instance_loader.cpp reads them (look: ten little-endian uint16, size first,
    model second; pos: x, height, z).
    """
    names = statuses()
    rows = {}
    for match in NPC_LIST_ROW.finditer((REPO / "sql/npc_list.sql").read_text(encoding="utf-8")):
        look = bytes.fromhex(match.group(15))
        rows[int(match.group(1))] = {
            "script": match.group(2),
            "look_size": int.from_bytes(look[0:2], "little"),
            "model": int.from_bytes(look[2:4], "little"),
            "animation": int(match.group(10)),
            "status": names[int(match.group(13))],
            "entity_flags": int(match.group(14)),
            "pos": (float(match.group(4)), float(match.group(5)), float(match.group(6))),
        }
    return rows


def instance_entities():
    """The NPC and mob ids sql/instance_entities.sql lists for some instance."""
    text = (REPO / "sql/instance_entities.sql").read_text(encoding="utf-8")
    return {int(npc_id) for npc_id in re.findall(r"^INSERT INTO `instance_entities` VALUES \(\d+,(\d+)\);", text, re.M)}


def positions():
    """{id: ((x, height, z), door_id)} of every NPC, (0, 0, 0) for one without an at:."""
    found = {}
    for path in sorted((REPO / "data/zones").glob("*/npcs.yaml")):
        for match in ENTRY.finditer(path.read_text(encoding="utf-8")):
            at = re.search(r"^    at:\s+\[([^\]]*)\]", match.group(2), re.M)
            door_id = re.search(r"^      door_id:\s+(\d+)\s*$", match.group(2), re.M)
            found[int(match.group(1))] = (
                tuple(float(value) for value in at.group(1).split(",")[:3]) if at else (0.0, 0.0, 0.0),
                int(door_id.group(1)) if door_id else None,
            )
    return found


def in_world(npc):
    """
    Whether the map server puts the NPC in the world when the zone loads, and with HideFlag:
    (shown, hidden). Status normal or update spawns it (CNpcEntity::spawnable); a door with no
    status line spawns with HideFlag (CNpcEntity::setLoadedStatus).
    """
    hidden = npc["type"] == "door" and npc["status"] is None
    return (npc["status"] in ("normal", "update"), hidden)


def flags1(row):
    """The Flags1 names of a Mogsafe row that entity_flags fill (HideFlag is the status)."""
    return frozenset(flag for flag in row["flags"] if flag.split("=")[0].removeprefix("Flags1.") in FLAGS1_NAMES)


class NpcLooks(unittest.TestCase):
    """npc-left-1217: door animations without a door look, and NPCs sent twice at one spot."""

    @classmethod
    def setUpClass(cls):
        cls.npcs = npcs()
        cls.positions = positions()
        cls.animations = animations()
        cls.looks = by_lsb_id("npc_looks")
        cls.spots = defaultdict(list)
        for row in Change(HERE).load("same_spot").records():
            cls.spots[row["spot"]].append(row)
        cls.spot_ids = [
            int(npc_id) for npc_id in re.findall(r"\((\d+),\s", Change(HERE).load("same_spot").sql.split("] AS spots")[0])
        ]
        cls.instanced = instanced_zones()
        cls.npc_list = npc_list()
        cls.instance_entities = instance_entities()

    def loaded(self, npc_id):
        """
        What the map server loads for the NPC: its npc_list row in an instanced zone (with model,
        animation as a number, status and entity_flags), else npcs.yaml's entry in the same form.
        """
        npc = self.npcs[npc_id]
        if npc["zone"] in self.instanced:
            row = self.npc_list[npc_id]
            return {
                "model": row["model"], "animation": row["animation"],
                "status": row["status"], "entity_flags": row["entity_flags"],
            }
        return {
            "model": int(npc["model"]) if npc["model"] else None,
            "animation": self.animations[npc["animation"] or "none"],
            "status": npc["status"] or "disappear", "entity_flags": int(npc["entity_flags"] or 0),
        }

    def test_instanced_npcs_loaded_from_npc_list_agree_with_npcs_yaml(self):
        """
        Every NPC of the evidence in an instanced zone has an npc_list row; the instance loader
        builds the ones instance_entities lists (the Dormant Ramparts; Ajido-Marujido is in none).
        npcs.yaml says the same as the row: model, animation and entity_flags.
        """
        asked = DOORS_IN_RETAIL | MODELS_IN_RETAIL | NOT_SENT_IN_RETAIL | NO_EVIDENCE
        instanced = sorted(npc_id for npc_id in asked if self.npcs[npc_id]["zone"] in self.instanced)
        self.assertEqual(instanced, [17084688, 17084689, 17084690, 17084691, 17093446])
        self.assertEqual({npc_id for npc_id in instanced if npc_id in self.instance_entities},
                         {17084688, 17084689, 17084690, 17084691})
        for npc_id in instanced:
            npc = self.npcs[npc_id]
            row = self.npc_list[npc_id]
            with self.subTest(npc=npc_id, zone=npc["zone"]):
                self.assertEqual(row["script"], npc["script"])
                self.assertEqual(row["model"], int(npc["model"]))
                self.assertEqual(row["animation"], self.animations[npc["animation"] or "none"])
                self.assertEqual(row["entity_flags"], int(npc["entity_flags"] or 0))

    def test_dormant_ramparts_cleared_of_target_off_when_they_wake(self):
        """
        Each Dormant Rampart that the instance loads with TargetOffFlag (0x800) is woken by a script
        (setStatus normal) that also calls setUntargetable(false) on it within the next three lines.
        DORMANT_RAMPART[n] is GetTableOfIDs('Dormant_Rampart'), the ids in npcs.yaml's order.
        """
        ramparts = sorted(npc_id for npc_id, npc in self.npcs.items()
                          if npc["zone"] == "bhaflau_remnants" and npc["script"] == "Dormant_Rampart")
        self.assertEqual(ramparts, [17084688, 17084689, 17084690, 17084691])
        woken = defaultdict(list)
        for path in sorted((REPO / "scripts/zones/Bhaflau_Remnants").rglob("*.lua")):
            lines = path.read_text(encoding="utf-8").splitlines()
            bound = dict(re.findall(r"local (\w+)\s*=\s*GetNPCByID\(ID\.npc\.DORMANT_RAMPART\[(\d)\]", "\n".join(lines)))
            for number, line in enumerate(lines):
                direct = re.search(r"GetNPCByID\(ID\.npc\.DORMANT_RAMPART\[(\d)\], instance\):setStatus\(xi\.status\.NORMAL\)", line)
                local = re.search(r"(\w+):setStatus\(xi\.status\.NORMAL\)", line)
                if direct:
                    index, target = int(direct.group(1)), f"GetNPCByID(ID.npc.DORMANT_RAMPART[{direct.group(1)}], instance)"
                elif local and local.group(1) in bound:
                    index, target = int(bound[local.group(1)]), local.group(1)
                else:
                    continue
                after = "\n".join(lines[number + 1:number + 4])
                woken[index].append((path.name, f"{target}:setUntargetable(false)" in after))
        self.assertEqual(sorted(woken), [1, 2, 3, 4])
        for index, npc_id in enumerate(ramparts, 1):
            with self.subTest(rampart=index, npc=npc_id):
                if self.loaded(npc_id)["entity_flags"] & 0x800:
                    self.assertTrue(all(cleared for _, cleared in woken[index]), woken[index])

    def at_spot(self, npc_id):
        """The NPCs of npcs.yaml in the zone of npc_id within 0.06 yalms of it, npc_id included."""
        zone = self.npcs[npc_id]["zone"]
        here = self.positions[npc_id][0]
        return [
            other for other, (there, _) in self.positions.items()
            if self.npcs[other]["zone"] == zone and all(abs(a - b) < 0.06 for a, b in zip(here, there))
        ]

    def test_evidence(self):
        """Every NPC the query asked for is in one group, and only NO_EVIDENCE has no rows."""
        asked = DOORS_IN_RETAIL | MODELS_IN_RETAIL | NOT_SENT_IN_RETAIL | NO_EVIDENCE
        self.assertEqual(len(asked), 64)
        self.assertEqual(set(self.looks), asked - NO_EVIDENCE | {17134145, 17134235, 16990631})
        for npc_id in DOORS_IN_RETAIL | NOT_SENT_IN_RETAIL:
            with self.subTest(npc=npc_id):
                # A model at the spot is another NPC of npcs.yaml with that model (Apollyon's
                # NPC[294] and NPC[295], model 52, beside the Moogle 16933538 and _12j).
                others = {
                    int(self.npcs[other]["model"]) for other in self.at_spot(npc_id)
                    if other != npc_id and self.npcs[other]["model"]
                }
                own = [row for row in self.looks[npc_id] if row["animations"] and row["model_id"] not in others]
                self.assertEqual({row["sub_kind"] for row in own}, {None})
        for npc_id in MODELS_IN_RETAIL:
            with self.subTest(npc=npc_id):
                self.assertEqual({row["sub_kind"] for row in own_rows(self.looks[npc_id], npc_id)}, {0})

    def test_doors_in_retail_have_a_door_look(self):
        """
        Each has the door look and its name as door_id, the status of retail's HideFlag (none when
        retail hides it, normal when not), an animation retail sends it in, and retail's Flags1.
        """
        for npc_id in sorted(DOORS_IN_RETAIL):
            npc = self.npcs[npc_id]
            with self.subTest(npc=npc_id, zone=npc["zone"], script=npc["script"]):
                self.assertNotIn(npc["zone"], self.instanced)  # loaded from npcs.yaml
                rows = [row for row in self.looks[npc_id] if row["animations"] and row["sub_kind"] is None]
                self.assertEqual(npc["type"], "door")
                self.assertIsNone(npc["model"])
                name = int.from_bytes(npc["script"][:4].encode("ascii"), "little")
                self.assertEqual(self.positions[npc_id][1], name)
                hidden = {"Flags1.HideFlag=1" in row["flags"] for row in rows}
                self.assertEqual(len(hidden), 1)
                self.assertEqual(npc["status"], None if hidden == {True} else "normal")
                seen = set().union(*(row["animations"] for row in rows))
                self.assertIn(self.animations[npc["animation"] or "none"], seen)
                self.assertEqual({flags1(row) for row in rows}, {frozenset(flag_names(npc["entity_flags"]))})

    def test_models_in_retail_as_retail(self):
        """
        Each is loaded (npcs.yaml, or npc_list in an instanced zone) with a model retail sends,
        starts in an animation retail sends it in, and its
        entity_flags set only Flags1 bits that retail sends in some state and every bit that it
        sends in all (the Dormant Ramparts lose TargetOffFlag when they wake, which the scripts set).
        """
        for npc_id in sorted(MODELS_IN_RETAIL):
            npc = self.npcs[npc_id]
            loaded = self.loaded(npc_id)
            with self.subTest(npc=npc_id, zone=npc["zone"], script=npc["script"]):
                rows = own_rows(self.looks[npc_id], npc_id)
                self.assertIn(loaded["model"], {row["model_id"] for row in rows})
                seen = set().union(*(row["animations"] for row in rows))
                self.assertIn(loaded["animation"], seen)
                ours = flag_names(loaded["entity_flags"])
                self.assertLessEqual(ours, set().union(*(flags1(row) for row in rows)))
                self.assertGreaterEqual(ours, set.intersection(*(set(flags1(row)) for row in rows)))

    def test_not_sent_in_retail_stay_out_of_the_world(self):
        """
        No capture holds them, and their spot holds a door of npcs.yaml that retail's door there is;
        the map server puts none of them, nor any NO_EVIDENCE NPC, in the world.
        """
        for npc_id in sorted(NOT_SENT_IN_RETAIL):
            with self.subTest(npc=npc_id, zone=self.npcs[npc_id]["zone"]):
                self.assertNotIn(self.npcs[npc_id]["zone"], self.instanced)  # loaded from npcs.yaml
                doors = [other for other in self.at_spot(npc_id) if self.npcs[other]["type"] == "door"]
                self.assertTrue(doors)
                self.assertEqual(in_world(self.npcs[npc_id]), (False, False))
        for npc_id in sorted(NO_EVIDENCE):
            with self.subTest(npc=npc_id, zone=self.npcs[npc_id]["zone"]):
                self.assertNotIn(self.loaded(npc_id)["status"], ("normal", "update"))
                self.assertEqual(in_world(self.npcs[npc_id]), (False, False))

    def test_every_door_animation_without_a_door_look_settled(self):
        """
        Every NPC of npcs.yaml with a door's animation and no door look is one retail sends as a
        model in that animation (Apollyon's Exit, open), or one no capture holds (out of the world).
        A new one fails here until it is checked against retail.
        """
        left = {
            npc_id for npc_id, npc in self.npcs.items()
            if npc["animation"] in DOOR_ANIMATIONS and npc["type"] != "door"
        }
        self.assertEqual(left - NOT_SENT_IN_RETAIL - NO_EVIDENCE, {16933562})
        self.assertEqual(own_rows(self.looks[16933562], 16933562)[0]["animations"], [self.animations["open_door"]])

    def test_same_spot_as_retail(self):
        """
        Every spot where npcs.yaml puts two or more NPCs of one name in one zone into the world is in
        the evidence, and LSB sends no more entities there, shown, than retail does in one capture.
        Bastok Markets [S] _6lc and Bhaflau Thickets _1g2 send what retail sends in most captures:
        one door, shown.
        """
        groups = defaultdict(list)
        for npc_id, npc in self.npcs.items():
            here = self.positions[npc_id][0]
            if here != (0.0, 0.0, 0.0) and any(in_world(npc)):
                groups[(npc["zone"], npc["script"], here)].append(npc_id)
        self.assertLessEqual({min(ids) for ids in groups.values() if len(ids) > 1}, set(self.spot_ids))
        for spot, rows in sorted(self.spots.items()):
            npcs_here = [self.npcs[other] for other in self.at_spot(spot)]
            shown = sum(in_world(npc)[0] for npc in npcs_here)
            hidden = sum(in_world(npc)[1] for npc in npcs_here)
            with self.subTest(spot=spot, zone=self.npcs[spot]["zone"], script=self.npcs[spot]["script"]):
                self.assertLessEqual(shown, max(row["shown"] for row in rows))
                if spot in (17134145, 16990627):
                    most = max(rows, key=lambda row: row["captures"])
                    self.assertEqual((shown, hidden), (most["shown"], most["hidden"]))
        bastok = {(row["shown"], row["hidden"]): row["capture_ids"] for row in self.spots[17134145]}
        self.assertEqual(bastok[(1, 1)], ["BGALAi-zVUIa", "yQEMNiImShG-"])
        self.assertEqual(len(bastok[(1, 0)]), 35)
        self.assertEqual(self.npcs[17134235]["status"], "cutscene_only")


def instance_rows(rows, npc_id, pos):
    """
    The rows of instance_npcs for npc_list's NPC: its own id at its position within 0.15 yalms
    (npc_list rounds some positions: _22j -339.900, retail -339.98), or at (0, 0, 0) by id alone;
    else any id within 0.06 yalms of it, as retail renumbers ids between client versions.
    """
    def near(row, tolerance):
        return all(abs(a - b) < tolerance for a, b in zip(pos, (row["x"], row["h"], row["z"])))

    zone = (npc_id - 0x1000000) >> 12
    if pos == (0.0, 0.0, 0.0):
        return [row for row in rows[zone] if row["id"] == npc_id]
    return [row for row in rows[zone] if row["id"] == npc_id and near(row, 0.15)] or \
        [row for row in rows[zone] if near(row, 0.06)]


def newest_state(rows):
    """Whether retail's newest capture of the NPC sends it with HideFlag first: "hidden" or "shown"."""
    hidden = max((row["hidden_last_ms"] for row in rows if row["hidden"]), default=0)
    shown = max((row["shown_last_ms"] for row in rows if row["shown"]), default=0)
    if hidden > shown:
        return "hidden"
    return "shown"


class InstanceDoors(unittest.TestCase):
    """inst-doors-1217: instance NPCs loaded by the door rule of zoneutils::InsertNPCs, as retail."""

    @classmethod
    def setUpClass(cls):
        cls.npcs = npcs()
        cls.npc_list = npc_list()
        cls.instanced = instanced_zones()
        cls.instance_entities = instance_entities()
        cls.retail = defaultdict(list)
        for row in Change(HERE).load("instance_npcs").records():
            cls.retail[row["zone"]].append(row)
        cls.flags = defaultdict(list)
        for row in Change(HERE).load("instance_door_flags").records():
            cls.flags[row["entity_id"]].append(row)
        cls.zone_ids = {
            (npc_id - 0x1000000) >> 12 for npc_id, npc in cls.npcs.items() if npc["zone"] in cls.instanced
        }

    def instance_doors(self):
        """{id: npc_list row} of every door (look size 2) of an instanced zone that retail sends."""
        found = {}
        for npc_id, row in self.npc_list.items():
            if (npc_id - 0x1000000) >> 12 in self.zone_ids and row["look_size"] == 2:
                rows = instance_rows(self.retail, npc_id, row["pos"])
                if rows:
                    found[npc_id] = rows
        return found

    def test_instance_loader_loads_status_as_zones(self):
        """
        instance_loader.cpp hands npc_list's status to CNpcEntity::setLoadedStatus once the look is
        set, as zoneutils::InsertNPCs does (test_server_loads_hidden_doors). What setLoadedStatus
        does with it, src/test/tests/npc_hide_flag_tests.cpp runs.
        """
        loader = (REPO / "src/map/instance_loader.cpp").read_text(encoding="utf-8")
        npc_part = loader.split("CNpcEntity* PNpc = new CNpcEntity;", 1)[1].split("InsertNPC(PNpc);", 1)[0]
        self.assertNotRegex(npc_part, r"PNpc->status\s*=")
        body = npc_part.split("PNpc->look = look_t(sqlModelID);\n", 1)[1]
        code = [line.strip() for line in body.splitlines() if line.strip() and not line.strip().startswith("//")]
        self.assertEqual(code[0], 'PNpc->setLoadedStatus(rset->get<xi::Status>("status"));')

    def test_evidence(self):
        """Every instanced zone of LSB is in the snapshot, and retail hides these doors only."""
        self.assertEqual(self.zone_ids, set(self.retail))
        doors = self.instance_doors()
        self.assertGreater(len(doors), 500)
        hidden = {npc_id for npc_id, rows in doors.items() if newest_state(rows) == "hidden"}
        self.assertEqual(hidden, HIDDEN_INSTANCE_DOORS)

    def test_instance_doors_status_as_retail(self):
        """
        Every door an instance loads that retail hides in its newest captures has status Disappear
        in npc_list, so setLoadedStatus puts it in the world with HideFlag; every one retail shows
        has status normal. Which instances load each hidden door, InstanceDoorVisits checks.
        """
        for npc_id, rows in sorted(self.instance_doors().items()):
            expected = {"hidden": "disappear", "shown": "normal"}[newest_state(rows)]
            row = self.npc_list[npc_id]
            with self.subTest(npc=npc_id, script=row["script"]):
                if npc_id in self.instance_entities:
                    self.assertEqual(row["status"], expected)

    def test_hidden_instance_doors_as_retail(self):
        """
        Each hidden door an instance loads: its entity_flags set the Flags1 bits of retail's newest
        hidden state (HideFlag is the status), it starts in an animation retail sends it in, and
        npcs.yaml says what npc_list says (no status line, entity_flags, animation), as both hold
        it. Nyzul Isle _250 is sent by retail with SleepFlag beside HideFlag (status byte 6), which
        LSB, writing Disappear (2), does not send.
        """
        loaded = sorted(HIDDEN_INSTANCE_DOORS & self.instance_entities)
        self.assertEqual(loaded, [17023067, 17076969, 17080994, 17093423])
        self.assertEqual(set(self.flags), set(loaded))
        animations_by_name = animations()
        for npc_id in loaded:
            row = self.npc_list[npc_id]
            npc = self.npcs[npc_id]
            with self.subTest(npc=npc_id, script=row["script"]):
                newest = max(
                    (state for state in self.flags[npc_id] if "Flags1.HideFlag=1" in state["flags1"]),
                    key=lambda state: state["last_ms"],
                )
                self.assertEqual(
                    {flag for flag in newest["flags1"] if flag.split("=")[0].removeprefix("Flags1.") in FLAGS1_NAMES},
                    flag_names(row["entity_flags"]),
                )
                self.assertIn(row["animation"], newest["animations"])
                self.assertEqual(npc["type"], "door")
                self.assertIsNone(npc["status"])
                self.assertEqual(int(npc["entity_flags"]), row["entity_flags"])
                self.assertEqual(animations_by_name[npc["animation"]], row["animation"])
        nyzul = max(self.flags[17093423], key=lambda state: state["last_ms"])
        self.assertIn("Flags1.SleepFlag=1", nyzul["flags1"])


def instance_mobs(instance):
    """The names (no spaces, 15 characters) of the mobs instance_entities lists for the instance."""
    listed = {
        int(mob_id) for mob_id in re.findall(
            rf"^INSERT INTO `instance_entities` VALUES \({instance},(\d+)\);",
            (REPO / "sql/instance_entities.sql").read_text(encoding="utf-8"), re.M,
        )
    }
    names = set()
    for match in re.finditer(
        r"^INSERT INTO `mob_spawn_points` VALUES \((\d+),\d+,'[^']*','((?:[^'\\]|\\.)*)'",
        (REPO / "sql/mob_spawn_points.sql").read_text(encoding="utf-8"), re.M,
    ):
        if int(match.group(1)) in listed:
            names.add(re.sub(r"\s", "", match.group(2))[:15])
    return names


def instance_entities_by_instance():
    """{instance: ids} of sql/instance_entities.sql."""
    found = defaultdict(set)
    text = (REPO / "sql/instance_entities.sql").read_text(encoding="utf-8")
    for instance, npc_id in re.findall(r"^INSERT INTO `instance_entities` VALUES \((\d+),(\d+)\);", text, re.M):
        found[int(instance)].add(int(npc_id))
    return found


class InstanceDoorVisits(unittest.TestCase):
    """
    inst-doors-1217 review: each hidden instance door is loaded by exactly the instances whose zone
    visits hold it hidden, not by any instance of its zone.
    """

    @classmethod
    def setUpClass(cls):
        cls.casts = dict(INSTANCE_CASTS)
        cls.casts[7300] = instance_mobs(7300)
        cls.casts[7400] = instance_mobs(7400)
        cls.by_instance = instance_entities_by_instance()
        cls.npc_list = npc_list()
        visits = defaultdict(lambda: {"zone": None, "monsters": set(), "spots": []})
        for row in Change(HERE).load("instance_door_visits").records():
            visit = visits[(row["capture_id"], row["visit_idx"])]
            visit["zone"] = row["zone"]
            visit["monsters"] |= set(row["monsters"] or [])
            if row["lsb_id"] is not None:
                visit["spots"].append(row)
        cls.visits = defaultdict(list)
        for key, visit in visits.items():
            instances = cls.instances_of(visit["zone"], visit["monsters"])
            if len(instances) == 1:
                cls.visits[instances.pop()].append((key, visit))

    @classmethod
    def instances_of(cls, zone, monsters):
        """The LSB instances of the zone whose cast the visit's monsters hold."""
        found = {
            instance for instance, cast in cls.casts.items()
            if instance // 100 == zone and monsters & cast
        }
        # Waking the Colossus is fought against Alexander alone; Nashmeira's Plea has him with
        # Raubahn and Razfahd.
        if zone == 77 and "Alexander" in monsters and not monsters & INSTANCE_CASTS[7701]:
            found.add(7702)
        return found

    def held(self, instance, door):
        """The first HideFlag states of the entities at the door's spot in the instance's visits."""
        return [
            [row["hidden"] for row in visit["spots"] if row["lsb_id"] == door]
            for _, visit in self.visits[instance]
        ]

    def test_visits_per_instance(self):
        """The captures hold visits of every instance but Behind the Sluices."""
        self.assertEqual(
            {instance: len(self.visits[instance]) for instance in self.casts},
            {6000: 8, 6001: 2, 7300: 27, 7400: 10, 7700: 28, 7701: 29, 7702: 10, 25900: 0},
        )

    def test_hidden_doors_loaded_by_the_instances_that_hold_them(self):
        """
        For each hidden door, the instances whose instance_entities rows list it are exactly those
        of its zone with a visit that holds an entity at its spot with HideFlag. An instance with
        visits but no hidden entity there, while one of its visits holds another entity at the spot
        (so the client was in range), does not list it (Path of Darkness: _k5y only). An instance
        without visits of its cast lists no hidden door.
        """
        expected = {
            17023067: {6000, 6001},  # The Ashu Talif _1o3
            17076969: {7300},  # Zhayolm Remnants _21j
            17080994: {7400},  # Arrapago Remnants _22j
            17093423: {7701, 7702},  # Nyzul Isle _250
            17838388: set(),  # Rala Waterways [U] _77x
            17838389: set(),  # Rala Waterways [U] _77y
        }
        self.assertEqual(set(expected), HIDDEN_INSTANCE_DOORS)
        for door in sorted(HIDDEN_INSTANCE_DOORS):
            zone = (door - 0x1000000) >> 12
            instances = {instance for instance in self.by_instance if instance // 100 == zone}
            with self.subTest(door=door, script=self.npc_list[door]["script"]):
                evidenced = {
                    instance for instance in self.casts if instance // 100 == zone
                    and any(1 in states for states in self.held(instance, door))
                }
                self.assertEqual(evidenced, expected[door])
                loading = {instance for instance in instances if door in self.by_instance[instance]}
                self.assertEqual(loading, evidenced)
                if not evidenced:
                    self.assertIn(door, HIDDEN_DOORS_IN_NO_INSTANCE)
        # Path of Darkness: its visits hold _k5y shown at _250's spot, never _250.
        path = self.held(7700, 17093423)
        self.assertTrue(any(0 in states for states in path))
        self.assertFalse(any(1 in states for states in path))


class ZoneHiddenNpcs(unittest.TestCase):
    """
    inst-doors-1217: the NPCs of ordinary zones that LSB keeps out of the world while retail sends
    them hidden, and Bastok Markets [S] _6lg.
    """

    # Sih Gates and Moh Gates Moogles one to four and Rala Waterways NPC[12d]. A row's release ""
    # is a capture of an older client, whose ids these zones have since moved; the others are the
    # current clients ("Version ..." and the build numbers).
    MOOGLES = {17834289, 17875352, 17875353, 17875354, 17875355, 17879428, 17879429, 17879430, 17879431}

    @classmethod
    def setUpClass(cls):
        cls.npcs = npcs()
        cls.positions = positions()
        cls.rows = defaultdict(list)
        for row in Change(HERE).load("zone_hidden_npcs").records():
            cls.rows[row["id"]].append(row)

    def test_moogles_hidden_at_origin(self):
        """
        In every current client, retail sends the four Moogles of Sih Gates and of Moh Gates and
        Rala Waterways NPC[12d] (model 82) with HideFlag at (0, 0, 0). npcs.yaml gives them no at:,
        which is that position, and no status, which keeps them out of LSB's world. Whether the
        client draws anything for a hidden model at (0, 0, 0) is not in the captures, so they stay
        out (the load rule covers doors only).
        """
        for npc_id in sorted(self.MOOGLES):
            current = [row for row in self.rows[npc_id] if row["release"]]
            with self.subTest(npc=npc_id):
                self.assertTrue(current)
                self.assertEqual(
                    {(row["x"], row["h"], row["z"], row["sub_kind"], row["model_id"], row["hidden"]) for row in current},
                    {(0, 0, 0, 0, 82, 1)},
                )
                self.assertEqual(self.positions[npc_id][0], (0.0, 0.0, 0.0))
                self.assertIsNone(self.npcs[npc_id]["status"])
                self.assertEqual(self.npcs[npc_id]["model"], "82")

    def test_gates_moogles_five_to_eight_are_not_moogles(self):
        """
        npcs.yaml's Moogles five to eight of Sih Gates (17875356 to 17875359) and Moh Gates
        (17879432 to 17879435) are, in every current client, model 50 entities sent without
        HideFlag at the positions npcs.yaml gives the Scalable_Area four ids later: retail has four
        Moogles, not eight, and these ids number the next NPCs. They stay out of the world.
        """
        for first in (17875356, 17879432):
            for npc_id in range(first, first + 4):
                current = [row for row in self.rows[npc_id] if row["release"]]
                with self.subTest(npc=npc_id):
                    self.assertEqual({(row["model_id"], row["hidden"]) for row in current}, {(50, 0)})
                    self.assertEqual({(row["x"], row["h"], row["z"]) for row in current}, {self.positions[npc_id + 4][0]})
                    self.assertEqual(self.npcs[npc_id + 4]["script"], "Scalable_Area")
                    self.assertIsNone(self.npcs[npc_id]["status"])

    def test_bastok_markets_s_6lg_sent_shown(self):
        """
        Bastok Markets [S] _6lg: the current clients send it in two captures, both with the
        cutscene cast around _6lc (npc-left-1217), as a door without HideFlag, closed, at npcs.yaml's
        position; under the older client's numbering its id was another NPC. npcs.yaml's status
        normal sends it so. No capture shows a client near its spot outside that cutscene, so
        whether retail sends it at other times is not known.
        """
        current = [row for row in self.rows[17134242] if row["release"]]
        self.assertEqual(
            {(row["x"], row["h"], row["z"], row["sub_kind"], row["hidden"]) for row in current},
            {(112.038, -21.671, -9.128, None, 0)},
        )
        self.assertEqual(sorted(cid for row in current for cid in row["capture_ids"]), ["BGALAi-zVUIa", "yQEMNiImShG-"])
        self.assertEqual(self.positions[17134242][0], (112.038, -21.671, -9.128))
        self.assertEqual(self.npcs[17134242]["status"], "normal")


if __name__ == "__main__":
    unittest.main()
