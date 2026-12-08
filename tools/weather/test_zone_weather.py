#!/usr/bin/env python3
"""
Tests for the retail zone weather change. None of them opens a database connection.

    python3 -I tools/weather/test_zone_weather.py

- blob encoding and decoding, against LandSandBoat's own zone_weather.sql
- fog level derivation
- WeatherContainer::select (C++, built standalone with g++ when it is installed) against the
  generator's model of it, and the model's time shares against a simulation of the rolls
- the committed SQL files are what the generator writes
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gen_zone_weather as gen
from mogsafe_data import load_weather_by_zone

REPO_ROOT = gen.REPO_ROOT


def base_sql() -> str:
    return subprocess.run(
        [
            "git",
            "-C",
            str(REPO_ROOT),
            "show",
            f"{gen.BASE_COMMIT}:sql/zone_weather.sql",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


class BlobTest(unittest.TestCase):
    def test_round_trip_of_every_lsb_zone(self):
        self.assertEqual(len(gen.read_zone_weather(base_sql())), 300)
        for line in base_sql().splitlines():
            match = gen.INSERT_RE.match(line)
            if not match:
                continue
            blob = bytes.fromhex(match.group(2))
            self.assertEqual(
                gen.encode_blob(gen.decode_blob(blob)), blob, match.group(1)
            )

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

    def test_only_changed_rows_are_rewritten(self):
        text = base_sql()
        new_text, _, report = gen.generate(text, load_weather_by_zone())
        changed = {row["zone"] for row in report}
        old_lines, new_lines = text.split("\n"), new_text.split("\n")
        self.assertEqual(len(old_lines), len(new_lines))
        for old, new in zip(old_lines, new_lines):
            match = gen.INSERT_RE.match(old)
            if match and int(match.group(1)) in changed:
                continue
            self.assertEqual(old, new)


class FogLevelTest(unittest.TestCase):
    def test_night_window(self):
        # Ru'Lude Gardens: fog begins only from 21:00 to 06:59.
        begins = (40, 31, 33, 33, 35, 39, 13) + (0,) * 14 + (9, 34, 36)
        levels = gen.fog_levels(begins)
        self.assertEqual([h for h in range(24) if levels[h] == 0], list(range(7, 21)))
        self.assertEqual(max(levels), gen.FOG_LEVEL_MAX)

    def test_any_hour(self):
        levels = gen.fog_levels((10,) * 24)
        self.assertEqual(levels, (gen.FOG_LEVEL_MAX,) * 24)

    def test_few_begins_close_no_hour(self):
        # Two begins cannot show that fog never begins in the other 22 hours.
        levels = gen.fog_levels((0, 0, 0, 1) + (0,) * 18 + (1, 0))
        self.assertTrue(all(level > 0 for level in levels))

    def test_short_gap_with_few_begins_stays_open(self):
        # 44 begins: two empty hours should have held 3.7, below ln(100).
        begins = [2] * 24
        begins[11] = begins[12] = 0
        begins[0] = begins[1] = 4
        levels = gen.fog_levels(tuple(begins))
        self.assertTrue(all(level > 0 for level in levels))

    def test_short_gap_with_many_begins_closes(self):
        begins = [20] * 24
        begins[11] = begins[12] = 0
        levels = gen.fog_levels(tuple(begins))
        self.assertEqual([h for h in range(24) if levels[h] == 0], [11, 12])

    def test_hold_limit(self):
        levels = gen.fog_levels((40, 31, 33, 33, 35, 39, 13) + (0,) * 14 + (9, 34, 36))
        self.assertEqual(gen.fog_hold_limit(levels, 5 * 60 + 30), 90)
        self.assertEqual(gen.fog_hold_limit((15,) * 24, 0), float("inf"))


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
        zones = gen.read_zone_weather(gen.ZONE_WEATHER_SQL.read_text())
        fog = read_fog_sql()
        rng = random.Random(7)
        for zone in (245, 249, 102):
            days, levels = zones[zone], fog[zone]
            expected = gen.time_shares(days, levels)
            simulated = simulate(days, levels, rng, rolls=200_000)
            for weather, share in expected.items():
                self.assertAlmostEqual(
                    simulated.get(weather, 0), share, delta=0.01, msg=zone
                )


def simulate(days, levels, rng, rolls):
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
        if picked == gen.FOG and rng.randrange(15) >= levels[hour]:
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
            hold = min(hold, gen.fog_hold_limit(levels, minute % 1440))
        time[picked] += hold
        minute += hold
    whole = sum(time.values())
    return {weather: t / whole for weather, t in time.items()}


def read_fog_sql() -> dict[int, tuple[int, ...]]:
    rows = re.findall(
        r"VALUES \((\d+),'([0-9a-f]{24})'\);", gen.ZONE_WEATHER_FOG_SQL.read_text()
    )
    return {int(zone): tuple(int(d, 16) for d in hours) for zone, hours in rows}


class GeneratedTest(unittest.TestCase):
    def test_committed_sql_is_the_generator_output(self):
        weather_sql, fog_sql, _ = gen.generate(base_sql(), load_weather_by_zone())
        self.assertTrue(
            weather_sql == gen.ZONE_WEATHER_SQL.read_text(), "sql/zone_weather.sql"
        )
        self.assertTrue(
            fog_sql == gen.ZONE_WEATHER_FOG_SQL.read_text(), "zone_weather_fog.sql"
        )

    def test_every_retail_weather_is_in_the_table(self):
        zones = gen.read_zone_weather(gen.ZONE_WEATHER_SQL.read_text())
        for zone, seen in load_weather_by_zone().items():
            if zone not in zones:
                continue
            present = {w for day in zones[zone] for w in day}
            self.assertLessEqual(set(seen), present, zone)

    def test_fog_rows_are_the_zones_with_fog(self):
        zones = gen.read_zone_weather(gen.ZONE_WEATHER_SQL.read_text())
        with_fog = {
            zone for zone, days in zones.items() if any(gen.FOG in day for day in days)
        }
        self.assertEqual(set(read_fog_sql()), with_fog)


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
        self.assertGreater(check_sql(gen.ZONE_WEATHER_FOG_SQL.read_text()), 0)

    def test_checker_rejects_bad_sql(self):
        good = gen.ZONE_WEATHER_FOG_SQL.read_text()
        for bad in (
            good.replace("'),", "',") if "')," in good else good.replace("');", "'"),
            good.replace("char(24)", "char(2)"),
            good.replace("CREATE TABLE", "CREATE TABEL"),
            good.replace(",'", ",'g", 1),
        ):
            with self.assertRaises(ValueError):
                check_sql(bad)


if __name__ == "__main__":
    unittest.main()
