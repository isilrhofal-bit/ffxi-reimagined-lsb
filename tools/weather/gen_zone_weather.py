#!/usr/bin/env python3
"""
Adds the weathers retail shows in a zone, and LandSandBoat never gives there, to the zone's
weather table, and derives each zone's fog rule. Source: Mogsafe retail captures, read from
the snapshots of queries.toml through tools/mogsafe.

    python3 -I tools/weather/gen_zone_weather.py            rewrite the two SQL files
    python3 -I tools/weather/gen_zone_weather.py --check    exit 1 if they differ from the output
    python3 -I tools/weather/gen_zone_weather.py --report   print the per-zone result
    python3 -I tools/weather/gen_zone_weather.py --refresh  print the Mogsafe queries to rerun

Writes:
    sql/zone_weather.sql      the rows of the zones that gain a weather, in the current file
    sql/zone_weather_fog.sql  the fog rule of each zone the captures settle

How LSB picks weather (CZone::UpdateWeather, WeatherContainer::select)
    Each zone has one entry per day of the 2160-day cycle: three weathers, normal, common and
    rare, packed as 5-bit fields in a 16-bit value (normal << 10 | common << 5 | rare). The
    blob stores a value only on the days it changes; a 0 means "same as the day before". Bit
    15 marks a day whose three weathers are all None, which would otherwise read as 0. Every
    3 to 30 Earth minutes the zone rolls: rare 15 %, common 35 %, normal 50 %.

    Fog, in a zone with a row in sql/zone_weather_fog.sql: a level 0-15 per Vana'diel hour.
    When the roll picks fog, fog is kept with chance level / 15; otherwise the roll picks again
    among the day's other weathers, by their weights. Kept fog holds hold_min to hold_max
    Vana'diel minutes, the zone's retail fog durations, instead of the usual 3 to 30 Earth
    minutes. A row of 24 zeros means no fog. A zone without a row keeps LSB's fixed rule: fog
    from 02:00 to 07:00 outside cities, over weathers below hot spell.

Which zones are fitted (zone_evidence, weather_seen)
    - A zone needs ZONE_MIN_SECONDS of captures, from ZONE_MIN_CAPTURES captures, and a zone
      type that is not a battlefield (no type in its zone.yaml), instanced or dynamis. No
      script in this tree sets a zone's weather (scripts call setWeather only in commands and
      tests), so those zone types are the ones whose weather LSB sets by hand. Other zones keep
      LSB's table and its fog rule.
    - A weather counts as seen in a zone with WEATHER_MIN_SECONDS in effect, in
      WEATHER_MIN_CAPTURES captures. A weather seen only to begin, or below that, is not seen.

How a zone is fitted (fit_zone)
    1. Retail share of each seen weather: the Earth time the captures spent in the zone with
       that weather, over the time with any seen weather.
    2. Missing weathers: seen, and in none of the zone's 2160 days.
    3. Model: the expected share of time each weather holds under the rules above, per day of
       the cycle and averaged over the days. Within a day it takes the stationary distribution
       of roll times over the Vana'diel day (5-minute steps) and weighs each roll by how long
       its weather holds.
    4. Floors. A seen weather's floor is its retail share. A weather LSB has and the captures
       did not see keeps its LSB share up to the share the captures could have missed: one
       whose expected number of periods in the zone's capture time is 3 (a 5 % chance of
       seeing none), at the mean retail weather period. Every weather in the table keeps at
       least one slot, so a weather-spawned mob keeps its weather.
    5. Until each missing weather reaches its retail share, the missing weather furthest below
       its share takes one slot from the weather furthest above its floor. It takes the donor's
       rare slot first, then common, then normal (fog: common, normal, rare), on the next day
       in a fixed spread order of the cycle. A day keeps at least one weather that is not fog.

How the fog hours are derived (fog_levels)
    From the hours fog was seen to begin in that zone. An hour run with no fog begin is a
    no-fog run when, at the zone's own fog rate, it should have held at least ln(100) begins
    (a 1 % chance of none). Other hours get a level from their begin count, plus 24 begins
    spread evenly as a prior so few begins give flat levels, smoothed over the hour before and
    after, scaled so the highest hour is 15.

Which zones get which fog rule (fog_rule)
    - fog seen: its fog hours, and its fog durations' 10th to 90th percentile as the hold
      (when FOG_MIN_DURATIONS fog durations were seen; else those of all zones);
    - fog not seen at all, no mob that spawns only in fog, and the captures would have seen
      the fog LSB's fixed rule gives (its share, 5/24 of the time over weathers below hot spell
      outside cities, is above the share the captures could have missed, see Floors): 24
      zeros, no fog;
    - otherwise (fog seen below the minimum, a fog mob the captures do not settle, or too
      few captures to rule out LSB's fog): no row, so LSB's fixed fog rule stays.

Rows written to sql/zone_weather.sql end with the comment "weather from tools/weather, LSB row
<hash>", the hash of the LSB row they were made from. The generator writes into the current
file and refuses a row that is neither the base row nor such a row made from the same base
row, so a merge from LandSandBoat that changes a fitted zone's row stops it instead of being
overwritten. Pass --base with a commit that has LandSandBoat's new file then.
"""

import argparse
import glob
import hashlib
import math
import os
import re
import struct
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from tools.mogsafe.snapshot import Change  # noqa: E402

CHANGE_DIR = Path(__file__).resolve().parent
ZONE_WEATHER_SQL = REPO_ROOT / "sql" / "zone_weather.sql"
ZONE_WEATHER_FOG_SQL = REPO_ROOT / "sql" / "zone_weather_fog.sql"
# The last commit whose sql/zone_weather.sql is LandSandBoat's, without this generator's rows.
BASE_COMMIT = "8527e50c8ffe207dad4c7d4b54a4d03a1cc78de5"

WEATHER_CYCLE = 2160
NONE = 0
FOG = 3
HOT_SPELL = 4
NORMAL, COMMON, RARE = 0, 1, 2
# CZone::UpdateWeather: roll < 15 rare, < 50 common, else normal.
SLOT_WEIGHTS = (0.50, 0.35, 0.15)

# Evidence a zone and a weather need (see the module docstring).
ZONE_MIN_SECONDS = 5 * 3600
ZONE_MIN_CAPTURES = 10
WEATHER_MIN_SECONDS = 600
WEATHER_MIN_CAPTURES = 2
UNSEEN_EXPECTED_PERIODS = 3
EXCLUDED_ZONE_TYPES = {None, "instanced", "dynamis"}

FOG_LEVEL_MAX = 15
NO_FOG_EXPECTED_BEGINS = math.log(100)
FOG_PRIOR_BEGINS = 24
FOG_MIN_DURATIONS = 20
NO_FOG = (0,) * 24

# CZone::UpdateWeather holds a weather GetRandomNumber(180, 1801) Earth seconds: 180-1800 s,
# 75-750 Vana'diel minutes (1 Earth second is 25 Vana'diel seconds).
HOLD_MIN = 180 * 25 / 60
HOLD_MAX = 1800 * 25 / 60
EARTH_SECONDS_PER_VANA_MINUTE = 60 / 25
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


@dataclass(frozen=True)
class FogRule:
    levels: tuple[int, ...]
    hold_min: int  # Vana'diel minutes
    hold_max: int


# ----------------------------------------------------------------------------------------------
# Mogsafe data


@dataclass(frozen=True)
class WeatherSeen:
    seconds: int
    captures: int
    starts: int
    starts_by_hour: tuple[int, ...]
    durations: int
    duration_sum: int
    duration_p10: float
    duration_p90: float
    capture_ids: frozenset[str]


def load_weather_by_zone(
    change_dir: Path = CHANGE_DIR,
) -> dict[int, dict[int, WeatherSeen]]:
    zones: dict[int, dict[int, WeatherSeen]] = {}
    for row in Change(change_dir).load("weather_by_zone").records():
        zones.setdefault(int(row["zone_id"]), {})[int(row["weather_id"])] = WeatherSeen(
            seconds=int(row["seconds"]),
            captures=int(row["captures"]),
            starts=int(row["starts"]),
            starts_by_hour=tuple(int(n) for n in row["starts_by_hour"]),
            durations=int(row["durations"]),
            duration_sum=int(row["duration_sum"]),
            duration_p10=float(row["duration_p10"]),
            duration_p90=float(row["duration_p90"]),
            capture_ids=frozenset(row["capture_ids"]),
        )
    return zones


# ----------------------------------------------------------------------------------------------
# LSB zone data


def zone_ids() -> dict[str, int]:
    ids = {}
    for line in (REPO_ROOT / "data" / "enums" / "zone.yaml").read_text().splitlines():
        match = re.match(r"^\s+(\w+):\s+(\d+)\s*$", line)
        if match:
            ids[match.group(1)] = int(match.group(2))
    return ids


def zone_types() -> dict[int, str | None]:
    """{zone id: its zone.yaml type, None when it has none}; zones without zone.yaml absent."""
    ids = zone_ids()
    types: dict[int, str | None] = {}
    for path in glob.glob(str(REPO_ROOT / "data" / "zones" / "*" / "zone.yaml")):
        name = os.path.basename(os.path.dirname(path))
        if name not in ids:
            continue
        match = re.search(r"^type:\s*\[(\w+)", Path(path).read_text(), re.M)
        types[ids[name]] = match.group(1) if match else None
    return types


def spawn_type_mobs(kind: str) -> dict[int, list[tuple[str, str | None]]]:
    """{zone id: [(mob, species)]} of the mobs.yaml entries whose spawn type includes `kind`."""
    ids = zone_ids()
    found: dict[int, list[tuple[str, str | None]]] = {}
    for path in sorted(
        glob.glob(str(REPO_ROOT / "data" / "zones" / "*" / "mobs.yaml"))
    ):
        zone = ids.get(os.path.basename(os.path.dirname(path)))
        name = species = None
        for line in Path(path).read_text().splitlines():
            match = re.match(r"^  ([^\s#:][^:]*):\s*$", line)
            if match:
                name, species = match.group(1), None
            match = re.match(r"^\s+species:\s+(\S+)", line)
            if match:
                species = match.group(1)
            match = re.match(r"^\s+type:\s+\[([^\]]*)\]", line)
            if match and kind in (t.strip() for t in match.group(1).split(",")):
                found.setdefault(zone, []).append((name, species))
    return found


# ----------------------------------------------------------------------------------------------
# zone_weather.sql blobs and rows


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
    r"^INSERT INTO `zone_weather` VALUES \((\d+),0x([0-9A-F]*)\);(?: -- (.*))?$"
)
MARK = "weather from tools/weather, LSB row "
MARK_RE = re.compile(r"(?:^|; )" + re.escape(MARK) + r"([0-9a-f]{12})$")


@dataclass(frozen=True)
class Row:
    zone: int
    blob: str  # hex, upper case
    comment: str | None

    @property
    def lsb_comment(self) -> str | None:
        """The comment without this generator's mark."""
        if self.comment is None:
            return None
        stripped = MARK_RE.sub("", self.comment)
        return stripped or None

    @property
    def mark(self) -> str | None:
        """The hash of the LSB row this generator made the row from, if it made it."""
        match = MARK_RE.search(self.comment or "")
        return match.group(1) if match else None

    def text(self) -> str:
        comment = f" -- {self.comment}" if self.comment else ""
        return (
            f"INSERT INTO `zone_weather` VALUES ({self.zone},0x{self.blob});{comment}"
        )


def row_hash(row: Row) -> str:
    return hashlib.sha256(row.text().encode()).hexdigest()[:12]


def read_rows(text: str) -> dict[int, Row]:
    rows = {}
    for line in text.splitlines():
        if not line.startswith("INSERT"):
            continue
        match = INSERT_RE.match(line)
        if not match:
            raise ValueError(f"zone_weather row not understood: {line[:60]}")
        rows[int(match.group(1))] = Row(
            int(match.group(1)), match.group(2), match.group(3)
        )
    return rows


def read_zone_weather(text: str) -> dict[int, list[Day]]:
    return {
        zone: decode_blob(bytes.fromhex(row.blob))
        for zone, row in read_rows(text).items()
    }


def generated_row(base: Row, days: list[Day]) -> Row:
    lsb = base.lsb_comment
    mark = MARK + row_hash(base)
    return Row(
        base.zone, encode_blob(days).hex().upper(), f"{lsb}; {mark}" if lsb else mark
    )


class BaseMismatch(ValueError):
    pass


def apply_rows(current_text: str, base_text: str, wanted: dict[int, list[Day]]) -> str:
    """
    The current file with every zone's row as this generator wants it: the fitted days for
    the zones in `wanted`, LSB's base row for the zones it made before and no longer fits.
    Refuses a row that LandSandBoat changed after the base (neither the base row nor a row
    this generator made from that same base row).
    """
    base = read_rows(base_text)
    lines = current_text.split("\n")
    problems = []
    for index, line in enumerate(lines):
        if not line.startswith("INSERT INTO `zone_weather`"):
            continue
        current = read_rows(line)
        ((zone, row),) = current.items()
        ours = row.mark is not None
        if zone not in wanted and not ours:
            continue
        if zone not in base:
            problems.append(f"zone {zone}: not in the base file")
            continue
        if not ours and row != base[zone]:
            problems.append(f"zone {zone}: LandSandBoat's row differs from the base")
            continue
        if ours and row.mark != row_hash(base[zone]):
            problems.append(
                f"zone {zone}: made from another LandSandBoat row than the base"
            )
            continue
        new = (
            base[zone]
            if zone not in wanted
            else generated_row(base[zone], wanted[zone])
        )
        lines[index] = new.text()
    missing = set(wanted) - set(read_rows(current_text))
    problems += [f"zone {zone}: no row in the current file" for zone in sorted(missing)]
    if problems:
        raise BaseMismatch(
            "sql/zone_weather.sql does not fit the base; after a merge from LandSandBoat, "
            "pass --base with a commit that has its new file:\n  "
            + "\n  ".join(problems)
        )
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------
# Fog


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


def fog_hold(seen: WeatherSeen | None, fallback: tuple[int, int]) -> tuple[int, int]:
    if seen is None or seen.durations < FOG_MIN_DURATIONS:
        return fallback
    low = round(seen.duration_p10)
    return low, max(low, round(seen.duration_p90))


def fallback_fog_hold(
    seen_by_zone: dict[int, dict[int, WeatherSeen]],
) -> tuple[int, int]:
    """The 10th and 90th percentiles of fog durations over all zones, weighted by count."""
    rows = [z[FOG] for z in seen_by_zone.values() if FOG in z and z[FOG].durations > 0]
    count = sum(r.durations for r in rows)
    low = round(sum(r.duration_p10 * r.durations for r in rows) / count)
    high = round(sum(r.duration_p90 * r.durations for r in rows) / count)
    return low, max(low, high)


def mean_period_seconds(seen_by_zone: dict[int, dict[int, WeatherSeen]]) -> float:
    """Mean retail weather duration in Earth seconds, over weathers that change (p90 <= a day)."""
    rows = [
        s
        for zone in seen_by_zone.values()
        for s in zone.values()
        if s.durations > 0 and s.duration_p90 <= 1440
    ]
    minutes = sum(s.duration_sum for s in rows) / sum(s.durations for s in rows)
    return minutes * EARTH_SECONDS_PER_VANA_MINUTE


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
def day_shares(day: Day, fog: FogRule) -> tuple[tuple[int, float], ...]:
    """Share of time each weather holds while the zone stays on `day`.

    Rolls follow each other: a roll at minute t holds its weather, and the next roll comes when
    the hold ends. Fog holds differ from the other weathers' and fog is kept more at some hours,
    so roll times are not uniform over the day. This finds their stationary distribution over
    the day in MODEL_STEP_MINUTES steps, then weighs each roll's weather by its expected hold.
    """
    steps = 24 * 60 // MODEL_STEP_MINUTES
    chances = []
    for step in range(steps):
        fog_chance = fog.levels[step * MODEL_STEP_MINUTES // 60] / FOG_LEVEL_MAX
        chances.append(pick_chances(day, fog_chance))

    rolls = [1.0 / steps] * steps
    if any(chance.get(FOG, 0.0) > 0 for chance in chances):
        rolls = roll_distribution(chances, fog)

    totals: Counter = Counter()
    for step in range(steps):
        for weather, chance in chances[step].items():
            hold = (HOLD_MIN + HOLD_MAX) / 2
            if weather == FOG:
                hold = (fog.hold_min + fog.hold_max) / 2
            totals[weather] += rolls[step] * chance * hold
    whole = sum(totals.values())
    return tuple(sorted((weather, time / whole) for weather, time in totals.items()))


def roll_distribution(chances: list[dict[int, float]], fog: FogRule) -> list[float]:
    """Stationary share of rolls per step of the day (power iteration)."""
    steps = len(chances)
    other = (
        math.ceil(HOLD_MIN / MODEL_STEP_MINUTES),
        math.floor(HOLD_MAX / MODEL_STEP_MINUTES),
    )
    fogged = (
        max(1, round(fog.hold_min / MODEL_STEP_MINUTES)),
        max(1, round(fog.hold_max / MODEL_STEP_MINUTES)),
    )
    size = 2 * steps + max(other[1], fogged[1]) + 2
    rolls = [1.0 / steps] * steps
    for _ in range(MODEL_ITERATIONS):
        # Difference array over two days, folded back onto one, for the uniform hold ranges.
        spread = [0.0] * size
        for step in range(steps):
            fog_mass = chances[step].get(FOG, 0.0) * rolls[step]
            add_uniform(
                spread, step + other[0], step + other[1], rolls[step] - fog_mass
            )
            if fog_mass:
                add_uniform(spread, step + fogged[0], step + fogged[1], fog_mass)
        new = [0.0] * steps
        running = 0.0
        for index in range(size - 1):
            running += spread[index]
            new[index % steps] += running
        rolls = new
    return rolls


def add_uniform(spread: list[float], low: int, high: int, mass: float) -> None:
    spread[low] += mass / (high - low + 1)
    spread[high + 1] -= mass / (high - low + 1)


def time_shares(days: list[Day], fog: FogRule) -> dict[int, float]:
    totals: Counter = Counter()
    for day, count in Counter(days).items():
        for weather, share in day_shares(day, fog):
            totals[weather] += share * count
    return {weather: time / len(days) for weather, time in totals.items()}


# ----------------------------------------------------------------------------------------------
# Evidence and fit


def zone_evidence(seen: dict[int, WeatherSeen]) -> tuple[int, int]:
    """(Earth seconds, captures) of a zone's captures."""
    seconds = sum(s.seconds for s in seen.values())
    captures = len(frozenset().union(*(s.capture_ids for s in seen.values())))
    return seconds, captures


def zone_settled(
    seen: dict[int, WeatherSeen], zone_type: str | None, typed: bool
) -> bool:
    seconds, captures = zone_evidence(seen)
    return (
        typed
        and zone_type not in EXCLUDED_ZONE_TYPES
        and seconds >= ZONE_MIN_SECONDS
        and captures >= ZONE_MIN_CAPTURES
    )


def weather_seen(s: WeatherSeen) -> bool:
    return s.seconds >= WEATHER_MIN_SECONDS and s.captures >= WEATHER_MIN_CAPTURES


def retail_shares(seen: dict[int, WeatherSeen]) -> dict[int, float]:
    counted = {weather: s.seconds for weather, s in seen.items() if weather_seen(s)}
    whole = sum(counted.values())
    if whole == 0:
        return {}
    return {weather: seconds / whole for weather, seconds in counted.items()}


def floors(
    days: list[Day], retail: dict[int, float], unseen_share: float, fog: FogRule
) -> dict[int, float]:
    """The share each weather in the table keeps when it gives slots (see the docstring)."""
    before = time_shares(days, fog)
    result = {}
    for weather, share in before.items():
        if weather in retail:
            result[weather] = retail[weather]
        else:
            result[weather] = min(share, unseen_share)
    return result


def fit_zone(
    days: list[Day],
    retail: dict[int, float],
    fog: FogRule,
    unseen_share: float = 0.0,
) -> tuple[list[Day], list[int]]:
    """The zone's days with the missing weathers added, and the weathers added."""
    present = {weather for day in days for weather in day}
    missing = sorted(w for w, share in retail.items() if share > 0 and w not in present)
    if not missing:
        return days, []

    floor = floors(days, retail, unseen_share, fog)
    for weather in missing:
        floor[weather] = retail[weather]

    days = list(days)
    totals: Counter = Counter()
    for day, count in Counter(days).items():
        for weather, time in day_shares(day, fog):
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

        # A missing weather's first slot may come from a weather at its floor, the closest to
        # exceeding it; later slots only from weathers above their floor.
        donors = sorted(
            (
                (shares.get(v, 0.0) - floor.get(v, 0.0), v)
                for v in slots
                if slots[v] > 1
                and v != target
                and (shares.get(v, 0.0) > floor.get(v, 0.0) or target not in placed)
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
        for weather, time in day_shares(old_day, fog):
            totals[weather] -= time
        for weather, time in day_shares(new_day, fog):
            totals[weather] += time
        last_gain[target] = totals[target] / sum(totals.values()) - before

    return days, missing


# ----------------------------------------------------------------------------------------------
# Output

FOG_SQL_HEADER = """\
-- Fog rule per zone, from Mogsafe retail captures; generated by
-- tools/weather/gen_zone_weather.py, do not edit by hand.
--
-- hours: one hex digit per Vana'diel hour, 00:00 first. When a zone's weather roll picks fog,
-- fog is kept with chance digit / 15 (f is always); otherwise the roll picks again among the
-- day's other weathers. 24 zeros: no fog.
-- hold_min, hold_max: kept fog lasts this many Vana'diel minutes (uniform), the 10th and 90th
-- percentile of the zone's retail fog durations.
-- A zone without a row keeps LSB's fixed rule: fog from 02:00 to 07:00 outside cities.

DROP TABLE IF EXISTS `zone_weather_fog`;
CREATE TABLE `zone_weather_fog` (
  `zone` smallint(5) NOT NULL,
  `hours` char(24) NOT NULL,
  `hold_min` smallint(5) NOT NULL,
  `hold_max` smallint(5) NOT NULL,
  PRIMARY KEY (`zone`)
) ENGINE=Aria TRANSACTIONAL=0 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

LOCK TABLES `zone_weather_fog` WRITE;
"""

FOG_SQL_FOOTER = "UNLOCK TABLES;\n"


def write_fog_sql(rules: dict[int, FogRule]) -> str:
    rows = [
        f"INSERT INTO `zone_weather_fog` VALUES "
        f"({zone},'{fog_levels_text(rule.levels)}',{rule.hold_min},{rule.hold_max});"
        for zone, rule in sorted(rules.items())
    ]
    return FOG_SQL_HEADER + "\n".join(rows) + "\n" + FOG_SQL_FOOTER


def legacy_fog_share(days: list[Day], city: bool) -> float:
    """Share of time LSB's fixed rule gives fog: 5 of 24 hours, over weathers below hot spell."""
    if city:
        return 0.0
    weight = sum(
        w
        for day in days
        for weather, w in zip(day, SLOT_WEIGHTS)
        if weather < HOT_SPELL
    )
    return 5 / 24 * weight / len(days)


def fog_rule(
    seen: dict[int, WeatherSeen],
    fog_mob: bool,
    fallback_hold: tuple[int, int],
    legacy_share: float,
    unseen_share: float,
) -> FogRule | None:
    """
    The zone's fog row: its fog hours when fog was seen; no fog when fog was not seen at all,
    no mob needs fog, and the captures would have seen the fog LSB's fixed rule gives
    (legacy_share above unseen_share); otherwise None, LSB's fixed rule.
    """
    fog = seen.get(FOG)
    if fog is not None and weather_seen(fog):
        return FogRule(fog_levels(fog.starts_by_hour), *fog_hold(fog, fallback_hold))
    if fog is None and not fog_mob and legacy_share > unseen_share:
        return FogRule(NO_FOG, *fallback_hold)
    return None


ALWAYS_FOG = FogRule((FOG_LEVEL_MAX,) * 24, round(HOLD_MIN), round(HOLD_MAX))


def generate(
    base_text: str,
    current_text: str,
    seen_by_zone: dict[int, dict[int, WeatherSeen]],
    types: dict[int, str | None] | None = None,
    fog_mob_zones: set[int] | None = None,
):
    """(new zone_weather.sql text, zone_weather_fog.sql text, per-zone report rows)."""
    if types is None:
        types = zone_types()
    if fog_mob_zones is None:
        fog_mob_zones = set(spawn_type_mobs("fog"))
    zones = read_zone_weather(base_text)
    fallback_hold = fallback_fog_hold(seen_by_zone)
    period = mean_period_seconds(seen_by_zone)
    wanted: dict[int, list[Day]] = {}
    rules: dict[int, FogRule] = {}
    report = []
    for zone in sorted(seen_by_zone):
        seen = seen_by_zone[zone]
        seconds, captures = zone_evidence(seen)
        if zone not in zones or not zone_settled(seen, types.get(zone), zone in types):
            report.append({"zone": zone, "kept": True, "hours": seconds / 3600,
                           "captures": captures, "type": types.get(zone, "no zone.yaml")})  # fmt: skip
            continue
        old_days = zones[zone]
        unseen = UNSEEN_EXPECTED_PERIODS * period / seconds
        legacy = legacy_fog_share(old_days, types.get(zone) == "city")
        rule = fog_rule(seen, zone in fog_mob_zones, fallback_hold, legacy, unseen)
        if rule is not None:
            rules[zone] = rule
        model_rule = rule if rule is not None else ALWAYS_FOG
        retail = retail_shares(seen)
        new_days, added = fit_zone(old_days, retail, model_rule, unseen)
        if added:
            wanted[zone] = new_days
        report.append(
            {
                "zone": zone,
                "kept": False,
                "added": added,
                "retail": retail,
                "before": time_shares(old_days, ALWAYS_FOG),
                "after": time_shares(new_days, model_rule),
                "hours": seconds / 3600,
                "captures": captures,
                "fog": rule,
                "not_seen": sorted(w for w, s in seen.items() if not weather_seen(s)),
            }
        )
    weather_sql = apply_rows(current_text, base_text, wanted)
    return weather_sql, write_fog_sql(rules), report


WEATHER_NAMES = {
    0: "none", 1: "sunshine", 2: "clouds", 3: "fog", 4: "hot spell", 5: "heat wave",
    6: "rain", 7: "squall", 8: "dust storm", 9: "sand storm", 10: "wind", 11: "gales",
    12: "snow", 13: "blizzards", 14: "thunder", 15: "thunderstorms", 16: "auroras",
    17: "stellar glare", 18: "gloom", 19: "darkness",
}  # fmt: skip


def print_report(report) -> None:
    for row in report:
        if row["kept"]:
            print(
                f"zone {row['zone']}: kept ({row['hours']:.1f} h, {row['captures']} captures, "
                f"type {row['type']})"
            )
            continue
        print(f"zone {row['zone']} ({row['hours']:.1f} h, {row['captures']} captures)")
        print("  added: " + (", ".join(WEATHER_NAMES[w] for w in row["added"]) or "-"))
        if row["not_seen"]:
            print(
                "  below the minimum: "
                + ", ".join(WEATHER_NAMES[w] for w in row["not_seen"])
            )
        rule = row["fog"]
        if rule is None:
            print("  fog: LSB's fixed rule")
        else:
            print(
                f"  fog: {fog_levels_text(rule.levels)} hold {rule.hold_min}-{rule.hold_max}"
            )
        weathers = sorted(set(row["retail"]) | set(row["before"]) | set(row["after"]))
        for w in weathers:
            print(
                f"  {WEATHER_NAMES[w]:14} retail {row['retail'].get(w, 0):6.1%}"
                f"  before {row['before'].get(w, 0):6.1%}  after {row['after'].get(w, 0):6.1%}"
            )


def git_show(rev: str, path: str) -> str:
    return subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"{rev}:{path}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="compare, do not write")
    parser.add_argument(
        "--report", action="store_true", help="print the per-zone result"
    )
    parser.add_argument(
        "--refresh", action="store_true", help="print the queries to rerun"
    )
    parser.add_argument(
        "--base", default=BASE_COMMIT, help="commit with LSB's own zone_weather.sql"
    )
    args = parser.parse_args()

    if args.refresh:
        print(Change(CHANGE_DIR).refresh_plan(), end="")
        return 0

    current = ZONE_WEATHER_SQL.read_text(encoding="utf-8")
    try:
        weather_sql, fog_sql, report = generate(
            git_show(args.base, "sql/zone_weather.sql"), current, load_weather_by_zone()
        )
    except BaseMismatch as error:
        print(error, file=sys.stderr)
        return 2

    if args.report:
        print_report(report)
        changed = [row for row in report if not row["kept"] and row["added"]]
        added = Counter(w for row in changed for w in row["added"])
        print(f"{len(changed)} zones changed, {sum(added.values())} weathers added")
        print(", ".join(f"{WEATHER_NAMES[w]} {n}" for w, n in added.most_common()))

    if args.check:
        current_fog = ""
        if ZONE_WEATHER_FOG_SQL.exists():
            current_fog = ZONE_WEATHER_FOG_SQL.read_text("utf-8")
        if current == weather_sql and current_fog == fog_sql:
            print("up to date")
            return 0
        print("sql/zone_weather.sql or sql/zone_weather_fog.sql differs")
        return 1

    ZONE_WEATHER_SQL.write_text(weather_sql, encoding="utf-8")
    ZONE_WEATHER_FOG_SQL.write_text(fog_sql, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
