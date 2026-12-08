#!/usr/bin/env python3
"""
Tests for the retail zone weather change. None of them opens a database connection.

    python3 -I tools/weather/test_zone_weather.py

- blob encoding, and how generated rows are applied to the current zone_weather.sql
- fog level derivation
- WeatherContainer's roll and fog rules (C++, built standalone with g++ when it is installed)
  against the generator's model, and the model's time shares against a simulation of the rolls
- the committed SQL files are what the generator writes, and the evidence minimums hold
- mobs that spawn in a weather or in fog still get it
- the SQL files' syntax, checked statement by statement without a database
"""

import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.weather import gen_zone_weather as gen  # noqa: E402

REPO_ROOT = gen.REPO_ROOT


@cache
def base_sql() -> str:
    return gen.git_show(gen.BASE_COMMIT, "sql/zone_weather.sql")


@cache
def seen_by_zone():
    return gen.load_weather_by_zone()


@cache
def current_zones():
    return gen.read_zone_weather(gen.ZONE_WEATHER_SQL.read_text())


@cache
def fog_rows() -> dict[int, gen.FogRule]:
    rows = re.findall(
        r"VALUES \((\d+),'([0-9a-f]{24})',(\d+),(\d+)\);",
        gen.ZONE_WEATHER_FOG_SQL.read_text(),
    )
    return {
        int(zone): gen.FogRule(tuple(int(d, 16) for d in hours), int(low), int(high))
        for zone, hours, low, high in rows
    }


class BlobTest(unittest.TestCase):
    def test_round_trip_of_every_lsb_zone(self):
        rows = gen.read_rows(base_sql())
        self.assertEqual(len(rows), 300)
        for row in rows.values():
            blob = bytes.fromhex(row.blob)
            self.assertEqual(gen.encode_blob(gen.decode_blob(blob)), blob, row.zone)

    def test_all_none_day_is_stored_with_the_flag(self):
        days = (
            [(1, 2, 2)] * 10 + [(0, 0, 0)] * 5 + [(1, 2, 2)] * (gen.WEATHER_CYCLE - 15)
        )
        blob = gen.encode_blob(days)
        values = list(memoryview(blob).cast("H"))
        self.assertEqual(values[10], gen.ALL_NONE_FLAG)
        self.assertEqual(values[11], 0)
        self.assertEqual(values[15], 1 << 10 | 2 << 5 | 2)
        self.assertEqual(gen.decode_blob(blob), days)


def replace_row(text: str, zone: int, row: gen.Row) -> str:
    return "\n".join(
        (
            row.text()
            if line.startswith(f"INSERT INTO `zone_weather` VALUES ({zone},")
            else line
        )
        for line in text.split("\n")
    )


class ApplyRowsTest(unittest.TestCase):
    """Generated rows go into the current file; LandSandBoat's later changes are not undone."""

    def setUp(self):
        self.base = base_sql()
        self.rows = gen.read_rows(self.base)
        self.days = gen.read_zone_weather(self.base)
        # Zone 249 gains rain; zone 136 keeps LSB's comment after its row.
        self.wanted = {
            249: [(10, 6, 6)] + self.days[249][1:],
            136: [(1, 1, 6)] + self.days[136][1:],
        }

    def test_from_the_base(self):
        out = gen.apply_rows(self.base, self.base, self.wanted)
        rows = gen.read_rows(out)
        for zone, days in self.wanted.items():
            self.assertEqual(gen.decode_blob(bytes.fromhex(rows[zone].blob)), days)
            self.assertEqual(rows[zone].mark, gen.row_hash(self.rows[zone]))
        self.assertTrue(rows[136].comment.startswith(self.rows[136].comment + "; "))
        self.assertEqual(rows[136].lsb_comment, self.rows[136].comment)
        changed = [z for z in rows if rows[z] != self.rows[z]]
        self.assertEqual(sorted(changed), [136, 249])

    def test_rerun_on_its_own_output(self):
        once = gen.apply_rows(self.base, self.base, self.wanted)
        self.assertEqual(gen.apply_rows(once, self.base, self.wanted), once)

    def test_a_zone_no_longer_fitted_gets_lsb_row_back(self):
        once = gen.apply_rows(self.base, self.base, self.wanted)
        out = gen.apply_rows(once, self.base, {249: self.wanted[249]})
        self.assertEqual(gen.read_rows(out)[136], self.rows[136])

    def test_lsb_change_to_a_fitted_zone_is_refused(self):
        upstream = gen.Row(249, gen.encode_blob([(2, 2, 2)] * 2160).hex().upper(), None)
        current = replace_row(self.base, 249, upstream)
        with self.assertRaises(gen.BaseMismatch):
            gen.apply_rows(current, self.base, self.wanted)

    def test_row_made_from_another_base_is_refused(self):
        other_base = gen.Row(
            249, gen.encode_blob([(2, 2, 2)] * 2160).hex().upper(), None
        )
        ours = gen.generated_row(other_base, self.wanted[249])
        current = replace_row(self.base, 249, ours)
        with self.assertRaises(gen.BaseMismatch):
            gen.apply_rows(current, self.base, self.wanted)

    def test_lsb_change_to_another_zone_is_kept(self):
        upstream = gen.Row(100, gen.encode_blob([(2, 2, 2)] * 2160).hex().upper(), None)
        current = replace_row(self.base, 100, upstream)
        out = gen.apply_rows(current, self.base, self.wanted)
        self.assertEqual(gen.read_rows(out)[100], upstream)

    def test_main_refuses_without_writing(self):
        upstream = gen.Row(249, gen.encode_blob([(2, 2, 2)] * 2160).hex().upper(), None)
        with self.assertRaises(gen.BaseMismatch):
            gen.generate(
                self.base, replace_row(self.base, 249, upstream), seen_by_zone()
            )


class FogLevelTest(unittest.TestCase):
    def test_night_window(self):
        # Ru'Lude Gardens: fog begins only from 21:00 to 06:59.
        begins = (40, 31, 33, 33, 35, 39, 13) + (0,) * 14 + (9, 34, 36)
        levels = gen.fog_levels(begins)
        self.assertEqual([h for h in range(24) if levels[h] == 0], list(range(7, 21)))
        self.assertEqual(max(levels), gen.FOG_LEVEL_MAX)

    def test_any_hour(self):
        self.assertEqual(gen.fog_levels((10,) * 24), (gen.FOG_LEVEL_MAX,) * 24)

    def test_few_begins_close_no_hour(self):
        levels = gen.fog_levels((0, 0, 0, 1) + (0,) * 18 + (1, 0))
        self.assertTrue(all(level > 0 for level in levels))

    def test_short_gap_with_few_begins_stays_open(self):
        # 44 begins: two empty hours should have held 3.7, below ln(100).
        begins = [2] * 24
        begins[11] = begins[12] = 0
        begins[0] = begins[1] = 4
        self.assertTrue(all(level > 0 for level in gen.fog_levels(tuple(begins))))

    def test_short_gap_with_many_begins_closes(self):
        begins = [20] * 24
        begins[11] = begins[12] = 0
        levels = gen.fog_levels(tuple(begins))
        self.assertEqual([h for h in range(24) if levels[h] == 0], [11, 12])


SELECT_CASES = [
    (1, 2, 2, 15),
    (1, 3, 2, 15),
    (1, 3, 2, 5),
    (3, 3, 2, 0),
    (3, 3, 3, 7),
    (3, 1, 3, 10),
    (6, 3, 3, 1),
    (0, 0, 3, 4),
]


class SelectTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("g++"), "g++ is not installed")
    def test_cpp_select_matches_the_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = build_select_test(Path(tmp))
            stdin = "".join(f"{n} {c} {r} {level}\n" for n, c, r, level in SELECT_CASES)
            result = subprocess.run(
                [binary], input=stdin, capture_output=True, text=True, check=False
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), len(SELECT_CASES))
        for (n, c, r, level), line in zip(SELECT_CASES, lines):
            cpp = {
                int(k): float(v) for k, v in (item.split("=") for item in line.split())
            }
            model = gen.pick_chances((n, c, r), level / gen.FOG_LEVEL_MAX)
            model = {k: v for k, v in model.items() if v > 0}
            self.assertEqual(set(cpp), set(model), (n, c, r, level))
            for weather, chance in model.items():
                self.assertAlmostEqual(
                    cpp[weather], chance, places=9, msg=(n, c, r, level)
                )


def build_select_test(tmp: Path) -> str:
    """g++ build of weather_select_test.cpp and weather_container.cpp, with the weather enum
    header written from data/enums/weather.yaml (the build makes it with tools/codegen).
    """
    values = {}
    for line in (
        (REPO_ROOT / "data" / "enums" / "weather.yaml").read_text().splitlines()
    ):
        match = re.match(r"^\s+([a-z_]+):\s+(\d+)\s*$", line)
        if match:
            values["".join(p.capitalize() for p in match.group(1).split("_"))] = int(
                match.group(2)
            )
    header = tmp / "data" / "enums" / "weather.h"
    header.parent.mkdir(parents=True)
    body = "\n".join(f"    {name} = {value}," for name, value in values.items())
    header.write_text(
        "#pragma once\n#include <cstdint>\nnamespace xi\n{\nenum class Weather : uint16_t\n{\n"
        + body
        + "\n};\n}\n"
    )
    binary = tmp / "weather_select_test"
    subprocess.run(
        [
            "g++", "-std=c++23", "-O1", "-Wall", "-Werror",
            f"-I{tmp}", f"-I{REPO_ROOT / 'src'}", f"-I{REPO_ROOT / 'src' / 'map'}",
            str(REPO_ROOT / "tools" / "weather" / "weather_select_test.cpp"),
            str(REPO_ROOT / "src" / "map" / "weather_container.cpp"),
            "-o", str(binary),
        ],
        check=True,
    )  # fmt: skip
    return str(binary)


class ModelTest(unittest.TestCase):
    def test_time_shares_match_a_simulation(self):
        """The model's shares against rolls simulated the way CZone::UpdateWeather makes them."""
        rng = random.Random(7)
        for zone in (245, 249, 102):
            days, rule = current_zones()[zone], fog_rows()[zone]
            expected = gen.time_shares(days, rule)
            simulated = simulate(days, rule, rng, rolls=200_000)
            for weather, share in expected.items():
                self.assertAlmostEqual(
                    simulated.get(weather, 0), share, delta=0.01, msg=zone
                )


def simulate(days, rule, rng, rolls):
    time: Counter = Counter()
    minute = 0.0  # Vana'diel minutes since the start of the cycle
    for _ in range(rolls):
        day = days[int(minute // 1440) % gen.WEATHER_CYCLE]
        hour = int(minute % 1440 // 60)
        slot = rng.randrange(100)
        picked = (
            day[gen.RARE]
            if slot < 15
            else day[gen.COMMON] if slot < 50 else day[gen.NORMAL]
        )
        if picked == gen.FOG and rng.randrange(15) >= rule.levels[hour]:
            others = [(w, wt) for w, wt in zip(day, (50, 35, 15)) if w != gen.FOG]
            total = sum(wt for _, wt in others)
            picked = gen.NONE
            if total:
                pick = rng.randrange(total)
                for weather, weight in others:
                    if pick < weight:
                        picked = weather
                        break
                    pick -= weight
        hold = rng.randint(180, 1800) * 25 / 60
        if picked == gen.FOG:
            hold = rng.randint(rule.hold_min, rule.hold_max)
        time[picked] += hold
        minute += hold
    whole = sum(time.values())
    return {weather: t / whole for weather, t in time.items()}


class GeneratedTest(unittest.TestCase):
    def test_committed_sql_is_the_generator_output(self):
        current = gen.ZONE_WEATHER_SQL.read_text()
        weather_sql, fog_sql, _ = gen.generate(base_sql(), current, seen_by_zone())
        self.assertTrue(weather_sql == current, "sql/zone_weather.sql")
        self.assertTrue(
            fog_sql == gen.ZONE_WEATHER_FOG_SQL.read_text(), "zone_weather_fog.sql"
        )

    def test_every_weather_seen_is_in_the_table(self):
        types = gen.zone_types()
        for zone, seen in seen_by_zone().items():
            if zone not in current_zones() or not gen.zone_settled(
                seen, types.get(zone), zone in types
            ):
                continue
            present = {w for day in current_zones()[zone] for w in day}
            self.assertLessEqual(set(gen.retail_shares(seen)), present, zone)

    def test_every_lsb_weather_stays(self):
        base = gen.read_zone_weather(base_sql())
        for zone, days in current_zones().items():
            before = {w for day in base[zone] for w in day}
            after = {w for day in days for w in day}
            self.assertLessEqual(before, after, zone)

    def test_zones_below_the_minimum_keep_lsb(self):
        base = gen.read_rows(base_sql())
        rows = gen.read_rows(gen.ZONE_WEATHER_SQL.read_text())
        types = gen.zone_types()
        kept = 0
        for zone, seen in seen_by_zone().items():
            if zone in base and not gen.zone_settled(
                seen, types.get(zone), zone in types
            ):
                self.assertEqual(rows[zone], base[zone], zone)
                self.assertNotIn(zone, fog_rows(), zone)
                kept += 1
        self.assertGreater(kept, 0)
        # Throne Room (709 s), Ship bound for Selbina, pirates (0.8 h), Walk of Echoes, Dynamis.
        for zone in (229, 227, 182, 134):
            self.assertEqual(rows[zone], base[zone], zone)

    def test_weathers_below_the_minimum_are_not_added(self):
        base = gen.read_zone_weather(base_sql())
        for zone, seen in seen_by_zone().items():
            if zone not in base:
                continue
            before = {w for day in base[zone] for w in day}
            after = {w for day in current_zones()[zone] for w in day}
            for weather in after - before:
                self.assertTrue(gen.weather_seen(seen[weather]), (zone, weather))
        # Fog in Mog Garden: one observation of 124 s.
        self.assertNotIn(gen.FOG, {w for day in current_zones()[280] for w in day})

    def test_fog_rows_are_the_zones_with_fog(self):
        with_fog = {
            z for z, days in current_zones().items() if any(gen.FOG in d for d in days)
        }
        open_rows = {z for z, rule in fog_rows().items() if any(rule.levels)}
        self.assertEqual(open_rows, with_fog)
        for rule in fog_rows().values():
            self.assertTrue(1 <= rule.hold_min <= rule.hold_max, rule)


# ----------------------------------------------------------------------------------------------
# Mobs that need a weather

# zoneutils::GetWeatherElement, by weather id.
WEATHER_ELEMENT = [0, 0, 0, 0, 1, 1, 6, 6, 4, 4, 3, 3, 2, 2, 5, 5, 7, 7, 8, 8]


@cache
def species_elements() -> dict[str, tuple[str, int]]:
    """{species: (ecosystem, element id)} from data/ecosystems.yaml; element 0 when none."""
    elements = {}
    for line in (
        (REPO_ROOT / "data" / "enums" / "element.yaml").read_text().splitlines()
    ):
        match = re.match(r"^\s+(\w+):\s+(\d+)\s*$", line)
        if match:
            elements[match.group(1)] = int(match.group(2))
    stack: list[tuple[int, str]] = []
    found: dict[str, tuple[str, int]] = {}
    for line in (REPO_ROOT / "data" / "ecosystems.yaml").read_text().splitlines():
        match = re.match(r"^(\s*)([a-z_]+):\s*(\S*)", line)
        if not match:
            continue
        indent, key, value = len(match.group(1)), match.group(2), match.group(3)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, key))
        path = [k for _, k in stack]
        if (
            len(path) >= 6
            and path[0] == "ecosystems"
            and path[4] == "species"
            and len(path) == 6
        ):
            found.setdefault(path[5], (path[1], 0))
        if key == "element" and value and "species" in path:
            species = path[path.index("species") + 1]
            found[species] = (path[1], elements[value])
    return found


class MobTest(unittest.TestCase):
    def test_weather_mobs_keep_their_weather(self):
        """A mob that spawns in its element's weather (spawn type [weather]) still gets it."""
        base = gen.read_zone_weather(base_sql())
        checked = 0
        for zone, mobs in gen.spawn_type_mobs("weather").items():
            if zone not in base:
                continue
            for mob, species in mobs:
                ecosystem, element = species_elements().get(species, (None, 0))
                if ecosystem != "elemental":
                    continue  # SpawnHandler applies the weather only to elementals
                had = {
                    w
                    for day in base[zone]
                    for w in day
                    if WEATHER_ELEMENT[w] == element
                }
                has = {
                    w
                    for d in current_zones()[zone]
                    for w in d
                    if WEATHER_ELEMENT[w] == element
                }
                if had:
                    self.assertTrue(has, (zone, mob))
                    checked += 1
        self.assertGreater(checked, 100)
        # Light_Elemental in Behemoth's Dominion: auroras and stellar glare.
        self.assertTrue({16, 17} <= {w for d in current_zones()[127] for w in d})

    def test_every_zone_with_a_fog_mob_has_fog(self):
        types = gen.zone_types()
        for zone, mobs in gen.spawn_type_mobs("fog").items():
            days = current_zones()[zone]
            rule = fog_rows().get(zone)
            if rule is not None:
                self.assertTrue(any(rule.levels), (zone, mobs))
                self.assertTrue(any(gen.FOG in day for day in days), (zone, mobs))
                continue
            # LSB's fixed rule: fog outside cities, over a weather below hot spell.
            self.assertNotEqual(types.get(zone), "city", (zone, mobs))
            self.assertTrue(
                any(w < gen.HOT_SPELL for d in days for w in d), (zone, mobs)
            )
        # Will-o-the-Wisp (Meriphataud Mountains), Ignis Fatuus (Sauromugue Champaign): the
        # captures show no fog there, and no spawn of these mobs, so LSB's rule stays.
        self.assertNotIn(119, fog_rows())
        self.assertNotIn(120, fog_rows())


# ----------------------------------------------------------------------------------------------
# SQL syntax without a database: each statement must be one of the forms below, with literals
# that fit the columns its CREATE TABLE declares.

STATEMENT_FORMS = [
    re.compile(r"/\*!\d{5} .*\*/", re.S),
    re.compile(r"DROP TABLE IF EXISTS `\w+`"),
    re.compile(r"LOCK TABLES `\w+` WRITE"),
    re.compile(r"UNLOCK TABLES"),
]
CREATE_RE = re.compile(r"CREATE TABLE `(\w+)` \((.*)\) ENGINE=Aria [\w=\s]+", re.S)
COLUMN_RE = re.compile(
    r"`(\w+)` (smallint\(5\)|varbinary\((\d+)\)|char\((\d+)\))( NOT NULL| DEFAULT NULL)"
)
INSERT_RE = re.compile(r"INSERT INTO `(\w+)` VALUES \((.*)\)", re.S)


def sql_statements(text: str) -> list[str]:
    lines = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("--"):
            continue
        # A comment after the statement's ';' ("-- " runs to the end of the line).
        lines.append(re.sub(r";\s+-- .*$", ";", line))
    joined = "\n".join(lines)
    if not joined.rstrip().endswith(";"):
        raise ValueError("the last statement has no ';'")
    return [statement.strip() for statement in joined.split(";\n") if statement.strip()]


def check_sql(text: str) -> int:
    """Raises ValueError on a statement that does not fit; returns the INSERT count."""
    tables: dict[str, list[tuple[str, str]]] = {}
    inserts = 0
    for statement in sql_statements(text):
        statement = statement.rstrip(";")
        if any(form.fullmatch(statement) for form in STATEMENT_FORMS):
            continue
        create = CREATE_RE.fullmatch(statement)
        if create:
            columns = []
            for item in create.group(2).split(",\n"):
                item = item.strip()
                if item.startswith(("PRIMARY KEY", "UNIQUE KEY")):
                    continue
                column = COLUMN_RE.fullmatch(item)
                if not column:
                    raise ValueError(f"column: {item}")
                columns.append((column.group(1), column.group(2)))
            tables[create.group(1)] = columns
            continue
        insert = INSERT_RE.fullmatch(statement)
        if not insert:
            raise ValueError(f"statement: {statement[:120]}")
        columns = tables[insert.group(1)]
        values = insert.group(2).split(",")
        if len(values) != len(columns):
            raise ValueError(
                f"{len(values)} values for {len(columns)} columns: {statement[:80]}"
            )
        for value, (name, kind) in zip(values, columns):
            if kind.startswith("smallint"):
                ok = re.fullmatch(r"-?\d+", value) and -32768 <= int(value) <= 32767
            elif kind.startswith("varbinary"):
                size = int(re.search(r"\d+", kind).group())
                ok = (
                    re.fullmatch(r"0x(?:[0-9A-F]{2})*", value)
                    and len(value) - 2 <= 2 * size
                )
            else:
                size = int(re.search(r"\d+", kind).group())
                ok = re.fullmatch(r"'[0-9a-f]*'", value) and len(value) - 2 <= size
            if not ok:
                raise ValueError(f"{name} = {value[:40]} does not fit {kind}")
        inserts += 1
    return inserts


class SqlSyntaxTest(unittest.TestCase):
    def test_zone_weather(self):
        self.assertEqual(check_sql(gen.ZONE_WEATHER_SQL.read_text()), 300)

    def test_zone_weather_fog(self):
        self.assertEqual(
            check_sql(gen.ZONE_WEATHER_FOG_SQL.read_text()), len(fog_rows())
        )

    def test_checker_rejects_bad_sql(self):
        good = gen.ZONE_WEATHER_FOG_SQL.read_text()
        for bad in (
            good.replace(");\n", ",1);\n", 1),
            good.replace("char(24)", "char(2)"),
            good.replace("CREATE TABLE", "CREATE TABEL"),
            good.replace(",'", ",'g", 1),
        ):
            with self.assertRaises(ValueError):
                check_sql(bad)


if __name__ == "__main__":
    unittest.main()
