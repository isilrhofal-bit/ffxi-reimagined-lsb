#!/usr/bin/env python3
"""
Adds the weathers retail shows in a zone, and LandSandBoat never gives there, to the zone's
weather table, and derives each zone's fog hours. Source: Mogsafe retail captures (see
mogsafe_data.py; the result files are committed in data/).

    python3 -I tools/weather/gen_zone_weather.py            rewrite the two SQL files
    python3 -I tools/weather/gen_zone_weather.py --check    exit 1 if they differ from the output
    python3 -I tools/weather/gen_zone_weather.py --report   print what changed, per zone

Writes:
    sql/zone_weather.sql      only the rows of the zones that gain a weather
    sql/zone_weather_fog.sql  the fog hours of each zone that gains fog

How LSB picks weather (CZone::UpdateWeather, WeatherContainer::select)
    Each zone has one entry per day of the 2160-day cycle: three weathers, normal, common and
    rare, packed as 5-bit fields in a 16-bit value (normal << 10 | common << 5 | rare). The
    blob stores a value only on the days it changes; a 0 means "same as the day before". Every
    3 to 30 Earth minutes the zone rolls: rare 15 %, common 35 %, normal 50 %. Bit 15 marks a
    day whose three weathers are all None, which would otherwise read as 0.

    Fog: a zone in sql/zone_weather_fog.sql has a level 0-15 per Vana'diel hour. When the roll
    picks fog, fog is kept with chance level / 15; otherwise the roll picks again among the
    day's other weathers, by their own weights. Fog that is kept ends, at the latest, when the
    next hour with level 0 begins.

How a zone is fitted
    1. Retail share of each weather: the Earth time the captures spent in the zone with that
       weather, over all the time they spent in the zone. A weather seen to begin but never
       seen in effect gets its share of the begins instead, then all shares are scaled to sum 1.
    2. Missing weathers: retail share > 0, and in none of the zone's 2160 days.
    3. Model: the expected share of time each weather holds under the rules above, per day of
       the cycle and averaged over the days. Within a day it takes the stationary distribution
       of roll times over the Vana'diel day (5-minute steps; fog that ends at a no-fog hour
       makes rolls gather there) and weighs each roll by how long its weather holds.
    4. Until each missing weather reaches its retail share, the missing weather furthest below
       its share takes one slot from the weather that most exceeds its own retail share (a
       weather retail never showed exceeds by its whole share). It takes the donor's rare slot
       first, then common, then normal, on the next day in a fixed spread order of the cycle,
       so the added weather lands on days spread over the whole cycle and LSB's own normal
       weathers stay normal as long as possible. A day keeps at least one weather that is not
       fog; fog takes the common slot first, then normal, then rare, so a day can hold fog in
       85 % of its rolls. Each weather retail shows keeps at least one slot. Weathers LSB
       already has are not changed except as donors.

How the fog hours are derived (fog_levels)
    From the hours fog was seen to begin in that zone. An hour run with no fog begin is a
    no-fog run when, at the zone's own fog rate, it should have held at least ln(100) begins
    (a 1 % chance of none). Other hours get a level from their begin count, plus 24 begins
    spread evenly as a prior so few begins give flat levels, smoothed over the hour before and
    after, scaled so the highest hour is 15.
"""

import argparse
import math
import re
import struct
import subprocess
import sys
from collections import Counter
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mogsafe_data import WeatherSeen, load_weather_by_zone

REPO_ROOT = Path(__file__).resolve().parents[2]
ZONE_WEATHER_SQL = REPO_ROOT / "sql" / "zone_weather.sql"
ZONE_WEATHER_FOG_SQL = REPO_ROOT / "sql" / "zone_weather_fog.sql"
# The last commit whose sql/zone_weather.sql is LandSandBoat's, without this generator's rows.
BASE_COMMIT = "8527e50c8ffe207dad4c7d4b54a4d03a1cc78de5"

WEATHER_CYCLE = 2160
NONE = 0
FOG = 3
NORMAL, COMMON, RARE = 0, 1, 2
# CZone::UpdateWeather: roll < 15 rare, < 50 common, else normal.
SLOT_WEIGHTS = (0.50, 0.35, 0.15)

FOG_LEVEL_MAX = 15
NO_FOG_EXPECTED_BEGINS = math.log(100)
FOG_PRIOR_BEGINS = 24

# CZone::UpdateWeather holds a weather GetRandomNumber(180, 1801) Earth seconds: 180-1800 s,
# 75-750 Vana'diel minutes (1 Earth second is 25 Vana'diel seconds).
HOLD_MIN = 180 * 25 / 60
HOLD_MAX = 1800 * 25 / 60
MODEL_STEP_MINUTES = 5
MODEL_ITERATIONS = 40

# Days are taken in this order: k * 1333 mod 2160 (1333 is coprime with 2160 and close to
# 2160 / golden ratio), so the first n days taken are spread over the whole cycle.
DAY_ORDER = tuple((k * 1333) % WEATHER_CYCLE for k in range(WEATHER_CYCLE))
assert len(set(DAY_ORDER)) == WEATHER_CYCLE

Day = tuple[int, int, int]

# Bit 15 of a day's value: unused by the three 5-bit weathers. Set, it makes a day whose
# weathers are all None (value 0) distinct from "same as the day before".
ALL_NONE_FLAG = 0x8000


# ----------------------------------------------------------------------------------------------
# zone_weather.sql blobs


def decode_blob(blob: bytes) -> list[Day]:
    """2160 days of (normal, common, rare), with LoadZoneWeather's 'same as before' for 0."""
    values = struct.unpack(f"<{WEATHER_CYCLE}H", blob)
    days: list[Day] = []
    current: Day = (NONE, NONE, NONE)
    for value in values:
        if value:
            current = ((value >> 10) & 0x1F, (value >> 5) & 0x1F, value & 0x1F)
        days.append(current)
    return days


def encode_blob(days: list[Day]) -> bytes:
    """Day 0 always gets a value; a later day only when it differs from the day before."""
    values = []
    previous: Day | None = None
    for day in days:
        if any(weather > 0x1F for weather in day):
            raise ValueError(f"weather id over 31 in {day}")
        if day == previous:
            values.append(0)
            continue
        value = day[NORMAL] << 10 | day[COMMON] << 5 | day[RARE]
        if value == 0:
            # 0 means "same as the day before", so a day of three None weathers sets the
            # padding bit to be stored (LoadZoneWeather masks it off).
            value = ALL_NONE_FLAG
        values.append(value)
        previous = day
    return struct.pack(f"<{WEATHER_CYCLE}H", *values)


# A row may end with a comment, which is kept.
INSERT_RE = re.compile(
    r"^INSERT INTO `zone_weather` VALUES \((\d+),0x([0-9A-F]*)\);( -- .*)?$"
)


def read_zone_weather(text: str) -> dict[int, list[Day]]:
    zones = {}
    for line in text.splitlines():
        if not line.startswith("INSERT"):
            continue
        match = INSERT_RE.match(line)
        if not match:
            raise ValueError(f"zone_weather row not understood: {line[:60]}")
        zones[int(match.group(1))] = decode_blob(bytes.fromhex(match.group(2)))
    return zones


def write_zone_weather(text: str, changed: dict[int, list[Day]]) -> str:
    """The SQL text with the rows of the changed zones replaced; other lines stay byte for byte."""
    lines = text.split("\n")
    seen = set()
    for index, line in enumerate(lines):
        match = INSERT_RE.match(line)
        if match and int(match.group(1)) in changed:
            zone = int(match.group(1))
            blob = encode_blob(changed[zone]).hex().upper()
            comment = match.group(3) or ""
            lines[index] = (
                f"INSERT INTO `zone_weather` VALUES ({zone},0x{blob});{comment}"
            )
            seen.add(zone)
    if seen != set(changed):
        raise ValueError(
            f"zones without a zone_weather row: {sorted(set(changed) - seen)}"
        )
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------
# Fog hours


def fog_levels(begins_by_hour: tuple[int, ...]) -> tuple[int, ...]:
    """A level 0-15 per Vana'diel hour, from the hours fog was seen to begin."""
    total = sum(begins_by_hour)
    if total == 0:
        return (FOG_LEVEL_MAX,) * 24

    allowed = [True] * 24
    # Runs of hours without a begin, wrapping around midnight. Start the walk just after a
    # nonzero hour so no run is split at the array's end.
    first = next(hour for hour in range(24) if begins_by_hour[hour] > 0)
    run: list[int] = []
    for step in range(1, 25):
        hour = (first + step) % 24
        if begins_by_hour[hour] == 0:
            run.append(hour)
            continue
        if run and total * len(run) / 24 >= NO_FOG_EXPECTED_BEGINS:
            for empty in run:
                allowed[empty] = False
        run = []

    hours = [hour for hour in range(24) if allowed[hour]]
    prior = FOG_PRIOR_BEGINS / len(hours)
    rate = [
        begins_by_hour[hour] + prior if allowed[hour] else 0.0 for hour in range(24)
    ]
    smooth = [0.0] * 24
    for hour in hours:
        near = [rate[(hour + d) % 24] for d in (-1, 0, 1) if allowed[(hour + d) % 24]]
        smooth[hour] = sum(near) / len(near)
    top = max(smooth)
    return tuple(
        max(1, round(FOG_LEVEL_MAX * smooth[hour] / top)) if allowed[hour] else 0
        for hour in range(24)
    )


def fog_levels_text(levels: tuple[int, ...]) -> str:
    return "".join(f"{level:x}" for level in levels)


def fog_hold_limit(levels: tuple[int, ...], minute: float) -> float:
    """Vana'diel minutes from `minute` (of the day) until the next hour with level 0 begins."""
    hour = int(minute // 60)
    for ahead in range(1, 25):
        if levels[(hour + ahead) % 24] == 0:
            return (hour + ahead) * 60 - minute
    return math.inf


def expected_hold(limit: float) -> float:
    """E[min(D, limit)] for D uniform on [HOLD_MIN, HOLD_MAX]."""
    if limit >= HOLD_MAX:
        return (HOLD_MIN + HOLD_MAX) / 2
    if limit <= HOLD_MIN:
        return limit
    below = (limit - HOLD_MIN) * (limit + HOLD_MIN) / 2
    above = (HOLD_MAX - limit) * limit
    return (below + above) / (HOLD_MAX - HOLD_MIN)


# ----------------------------------------------------------------------------------------------
# Selection model (mirrors WeatherContainer::select)


def pick_chances(day: Day, fog_chance: float) -> dict[int, float]:
    """Chance of each weather from one roll on `day`, when kept fog has chance `fog_chance`."""
    weights: Counter = Counter()
    for weather, weight in zip(day, SLOT_WEIGHTS):
        weights[weather] += weight
    fog_weight = weights.pop(FOG, 0.0)
    if fog_weight == 0.0:
        return dict(weights)

    chances = {FOG: fog_weight * fog_chance}
    rejected = fog_weight * (1 - fog_chance)
    if not weights:
        chances[NONE] = chances.get(NONE, 0.0) + rejected
        return chances
    rest = sum(weights.values())
    for weather, weight in weights.items():
        chances[weather] = chances.get(weather, 0.0) + weight * (1 + rejected / rest)
    return chances


@cache
def day_shares(day: Day, levels: tuple[int, ...]) -> tuple[tuple[int, float], ...]:
    """Share of time each weather holds while the zone stays on `day`.

    Rolls follow each other: a roll at minute t holds its weather, and the next roll comes when
    the hold ends. Fog that ends at the start of a hour with level 0 makes rolls gather there,
    so roll times are not uniform over the day. This finds their stationary distribution over
    the day in MODEL_STEP_MINUTES steps, then weighs each roll's weather by its expected hold.
    """
    steps = 24 * 60 // MODEL_STEP_MINUTES
    chances = []
    for step in range(steps):
        fog_chance = levels[step * MODEL_STEP_MINUTES // 60] / FOG_LEVEL_MAX
        chances.append(pick_chances(day, fog_chance))

    rolls = [1.0 / steps] * steps
    if any(FOG in chance for chance in chances):
        rolls = roll_distribution(chances, levels)

    totals: Counter = Counter()
    for step in range(steps):
        minute = step * MODEL_STEP_MINUTES
        for weather, chance in chances[step].items():
            limit = fog_hold_limit(levels, minute) if weather == FOG else math.inf
            totals[weather] += rolls[step] * chance * expected_hold(limit)
    whole = sum(totals.values())
    return tuple(sorted((weather, time / whole) for weather, time in totals.items()))


def roll_distribution(
    chances: list[dict[int, float]], levels: tuple[int, ...]
) -> list[float]:
    """Stationary share of rolls per step of the day (power iteration)."""
    steps = len(chances)
    first = math.ceil(HOLD_MIN / MODEL_STEP_MINUTES)
    last = math.floor(HOLD_MAX / MODEL_STEP_MINUTES)
    rolls = [1.0 / steps] * steps
    for _ in range(MODEL_ITERATIONS):
        # Difference array over two days, folded back onto one, for the uniform hold ranges.
        spread = [0.0] * (2 * steps + last + 2)
        point = [0.0] * steps
        for step in range(steps):
            fog = chances[step].get(FOG, 0.0) * rolls[step]
            other = rolls[step] - fog
            add_uniform(spread, step + first, step + last, other)
            if fog == 0.0:
                continue
            limit = fog_hold_limit(levels, step * MODEL_STEP_MINUTES)
            capped = last + 1
            if limit < HOLD_MAX:
                capped = math.ceil(limit / MODEL_STEP_MINUTES)
            if capped <= first:
                point[(step + max(capped, 1)) % steps] += fog
                continue
            held = (capped - first) / (last - first + 1)
            add_uniform(spread, step + first, step + capped - 1, fog * held)
            if capped <= last:
                point[(step + capped) % steps] += fog * (1 - held)
        new = point
        running = 0.0
        for index in range(len(spread) - 1):
            running += spread[index]
            new[index % steps] += running
        rolls = new
    return rolls


def add_uniform(spread: list[float], low: int, high: int, mass: float) -> None:
    spread[low] += mass / (high - low + 1)
    spread[high + 1] -= mass / (high - low + 1)


def time_shares(days: list[Day], levels: tuple[int, ...]) -> dict[int, float]:
    totals: Counter = Counter()
    for day, count in Counter(days).items():
        for weather, share in day_shares(day, levels):
            totals[weather] += share * count
    return {weather: time / len(days) for weather, time in totals.items()}


# ----------------------------------------------------------------------------------------------
# Fit


def retail_shares(seen: dict[int, WeatherSeen]) -> dict[int, float]:
    seconds = sum(s.seconds for s in seen.values())
    begins = sum(s.starts for s in seen.values())
    shares = {}
    for weather, s in seen.items():
        if s.seconds > 0:
            shares[weather] = s.seconds / seconds
        elif s.starts > 0:
            shares[weather] = s.starts / begins
    whole = sum(shares.values())
    return {weather: share / whole for weather, share in shares.items()}


def fit_zone(
    days: list[Day], retail: dict[int, float], levels: tuple[int, ...]
) -> tuple[list[Day], list[int]]:
    """The zone's days with the missing weathers added, and the weathers added."""
    present = {weather for day in days for weather in day}
    missing = sorted(w for w, share in retail.items() if share > 0 and w not in present)
    if not missing:
        return days, []

    days = list(days)
    totals: Counter = Counter()
    for day, count in Counter(days).items():
        for weather, time in day_shares(day, levels):
            totals[weather] += time * count
    next_index: dict[tuple[int, int, int], int] = {}
    last_gain = {weather: 0.0 for weather in missing}
    open_targets = set(missing)
    placed: set[int] = set()
    slots = Counter(weather for day in days for weather in day)

    while open_targets:
        whole = sum(totals.values())
        shares = {weather: time / whole for weather, time in totals.items()}
        below = [
            (retail[w] - shares.get(w, 0.0), w)
            for w in open_targets
            if retail[w] - shares.get(w, 0.0) > last_gain[w] / 2
        ]
        if not below:
            break
        _, target = max(below)
        # Fog keeps the rare slot for last, so a day can hold fog in its normal and common
        # slots (85 %) and still have a weather for a roll that does not keep fog.
        slot_order = (COMMON, NORMAL, RARE) if target == FOG else (RARE, COMMON, NORMAL)

        # Every missing weather gets at least one slot, from the weather closest to exceeding
        # its share when none exceeds it any more.
        donors = sorted(
            (
                (shares[v] - retail.get(v, 0.0), v)
                for v in shares
                if v != target
                and (shares[v] > retail.get(v, 0.0) or target not in placed)
            ),
            reverse=True,
        )
        taken = None
        for _, donor in donors:
            for slot in slot_order:
                key = (donor, slot, target)
                index = next_index.get(key, 0)
                while index < WEATHER_CYCLE:
                    day_number = DAY_ORDER[index]
                    index += 1
                    day = days[day_number]
                    if day[slot] != donor:
                        continue
                    # A weather retail shows keeps its last slot.
                    if slots[donor] == 1 and retail.get(donor, 0.0) > 0:
                        continue
                    new_day = tuple(
                        target if i == slot else w for i, w in enumerate(day)
                    )
                    # A day keeps a weather other than fog, for a roll that does not keep fog.
                    if all(weather == FOG for weather in new_day):
                        continue
                    taken = (day_number, day, new_day)
                    break
                next_index[key] = index
                if taken:
                    break
            if taken:
                break

        if not taken:
            open_targets.discard(target)
            continue

        day_number, old_day, new_day = taken
        days[day_number] = new_day
        placed.add(target)
        slots.subtract(old_day)
        slots.update(new_day)
        before = totals.get(target, 0.0) / whole
        for weather, time in day_shares(old_day, levels):
            totals[weather] -= time
        for weather, time in day_shares(new_day, levels):
            totals[weather] += time
        last_gain[target] = totals[target] / sum(totals.values()) - before

    return days, missing


# ----------------------------------------------------------------------------------------------
# Output

FOG_SQL_HEADER = """\
-- Fog hours per zone, from Mogsafe retail captures; generated by
-- tools/weather/gen_zone_weather.py, do not edit by hand.
--
-- hours: one hex digit per Vana'diel hour, 00:00 first. When a zone's weather roll picks fog,
-- fog is kept with chance digit / 15 (f is always); otherwise the roll picks again among the
-- day's other weathers. Fog ends, at the latest, when the next hour with digit 0 begins. A
-- zone without a row may have fog at any hour.

DROP TABLE IF EXISTS `zone_weather_fog`;
CREATE TABLE `zone_weather_fog` (
  `zone` smallint(5) NOT NULL,
  `hours` char(24) NOT NULL,
  PRIMARY KEY (`zone`)
) ENGINE=Aria TRANSACTIONAL=0 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

LOCK TABLES `zone_weather_fog` WRITE;
"""

FOG_SQL_FOOTER = "UNLOCK TABLES;\n"


def write_fog_sql(fog_hours: dict[int, tuple[int, ...]]) -> str:
    rows = [
        f"INSERT INTO `zone_weather_fog` VALUES ({zone},'{fog_levels_text(levels)}');"
        for zone, levels in sorted(fog_hours.items())
    ]
    return FOG_SQL_HEADER + "\n".join(rows) + "\n" + FOG_SQL_FOOTER


def generate(sql_text: str, seen_by_zone: dict[int, dict[int, WeatherSeen]]):
    """(new zone_weather.sql text, zone_weather_fog.sql text, per-zone report rows)."""
    zones = read_zone_weather(sql_text)
    changed: dict[int, list[Day]] = {}
    fog_hours: dict[int, tuple[int, ...]] = {}
    report = []
    for zone in sorted(seen_by_zone):
        if zone not in zones:
            continue
        seen = seen_by_zone[zone]
        retail = retail_shares(seen)
        levels = (FOG_LEVEL_MAX,) * 24
        if FOG in seen:
            levels = fog_levels(seen[FOG].starts_by_hour)
        old_days = zones[zone]
        new_days, added = fit_zone(old_days, retail, levels)
        if not added:
            continue
        changed[zone] = new_days
        if FOG in added:
            fog_hours[zone] = levels
        report.append(
            {
                "zone": zone,
                "added": added,
                "retail": retail,
                "before": time_shares(old_days, (FOG_LEVEL_MAX,) * 24),
                "after": time_shares(new_days, levels),
                "hours": sum(s.seconds for s in seen.values()) / 3600,
                "fog_hours": fog_hours.get(zone),
            }
        )
    return write_zone_weather(sql_text, changed), write_fog_sql(fog_hours), report


WEATHER_NAMES = {
    0: "none", 1: "sunshine", 2: "clouds", 3: "fog", 4: "hot spell", 5: "heat wave",
    6: "rain", 7: "squall", 8: "dust storm", 9: "sand storm", 10: "wind", 11: "gales",
    12: "snow", 13: "blizzards", 14: "thunder", 15: "thunderstorms", 16: "auroras",
    17: "stellar glare", 18: "gloom", 19: "darkness",
}  # fmt: skip


def print_report(report) -> None:
    for row in report:
        print(f"zone {row['zone']} ({row['hours']:.1f} h of captures)")
        print("  added: " + ", ".join(WEATHER_NAMES[w] for w in row["added"]))
        if row["fog_hours"]:
            print(f"  fog hours: {fog_levels_text(row['fog_hours'])}")
        weathers = sorted(set(row["retail"]) | set(row["before"]) | set(row["after"]))
        for w in weathers:
            print(
                f"  {WEATHER_NAMES[w]:14} retail {row['retail'].get(w, 0):6.1%}"
                f"  before {row['before'].get(w, 0):6.1%}  after {row['after'].get(w, 0):6.1%}"
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="compare, do not write")
    parser.add_argument(
        "--report", action="store_true", help="print the per-zone result"
    )
    parser.add_argument(
        "--base", default=BASE_COMMIT, help="commit with LSB's own zone_weather.sql"
    )
    args = parser.parse_args()

    # The fit reads LSB's own table, as it was before this generator first wrote to it. Run on
    # its own output it would find nothing missing, so the input comes from git. After a merge
    # from LandSandBoat that changes sql/zone_weather.sql, pass --base with a commit that has
    # LandSandBoat's new file and no output of this generator.
    original = ZONE_WEATHER_SQL.read_text(encoding="utf-8")
    base = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"{args.base}:sql/zone_weather.sql"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout

    weather_sql, fog_sql, report = generate(base, load_weather_by_zone())

    if args.report:
        print_report(report)
        added = Counter(w for row in report for w in row["added"])
        print(f"{len(report)} zones changed")
        print(", ".join(f"{WEATHER_NAMES[w]} {n}" for w, n in added.most_common()))

    if args.check:
        current_fog = (
            ZONE_WEATHER_FOG_SQL.read_text("utf-8")
            if ZONE_WEATHER_FOG_SQL.exists()
            else ""
        )
        ok = original == weather_sql and current_fog == fog_sql
        print(
            "up to date"
            if ok
            else "sql/zone_weather.sql or sql/zone_weather_fog.sql differs"
        )
        return 0 if ok else 1

    ZONE_WEATHER_SQL.write_text(weather_sql, encoding="utf-8")
    ZONE_WEATHER_FOG_SQL.write_text(fog_sql, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
