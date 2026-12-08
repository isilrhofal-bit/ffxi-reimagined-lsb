"""
Mogsafe data access for the zone weather generator.

This module holds the queries and reads their exported result files, and nothing else, so the
generator can move onto a shared Mogsafe client later by replacing this file.

The queries ran on the Mogsafe MCP server (read-only ClickHouse over retail captures) on
2026-12-08. Their results are committed beside this file:

- data/mogsafe_weather_by_zone.json: WEATHER_BY_ZONE_SQL
- data/mogsafe_weather_captures.txt: CAPTURES_SQL, one capture id per line
"""

import json
from dataclasses import dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
WEATHER_BY_ZONE_FILE = DATA_DIR / "mogsafe_weather_by_zone.json"
CAPTURES_FILE = DATA_DIR / "mogsafe_weather_captures.txt"

# One row per zone and weather.
#   seconds:        Earth seconds the captures spent in the zone while it had that weather. A
#                   capture's time runs from one weather row (zone-in 0x00A or weather 0x057) to
#                   the next row of the same capture, or to the end of the capture. One span
#                   counts at most 7200 s (the 99th percentile is 44 minutes).
#   captures:       captures that spent time in the zone with that weather.
#   starts:         times the weather was seen to begin (weather_starts, one row per begin
#                   however many captures saw it).
#   starts_by_hour: those begins by Vana'diel hour (tick % 1440 / 60).
WEATHER_BY_ZONE_SQL = """
WITH seg AS (
    SELECT w.capture_id AS capture_id, w.zone_id AS zone_id, w.weather_id AS weather_id,
           w.ts_ms AS ts_ms,
           leadInFrame(w.ts_ms, 1, toInt64(0)) OVER (
               PARTITION BY w.capture_id ORDER BY w.idx
               ROWS BETWEEN CURRENT ROW AND 1 FOLLOWING) AS nxt
    FROM weather w
    WHERE w.zone_id IS NOT NULL AND w.weather_id IS NOT NULL),
obs AS (
    SELECT s.zone_id AS zone, s.weather_id AS weather,
           toInt64(sum(least(if(s.nxt = 0, ifNull(c.end_ms, s.ts_ms), s.nxt) - s.ts_ms,
                             7200000)) / 1000) AS seconds,
           uniqExact(s.capture_id) AS captures
    FROM seg s LEFT JOIN (SELECT capture_id, end_ms FROM captures) c
        ON c.capture_id = s.capture_id
    GROUP BY zone, weather),
st AS (
    SELECT zone_id AS zone, weather_id AS weather, count() AS starts,
           sumForEach(arrayMap(h -> toUInt32(h = intDiv(tick % 1440, 60)), range(24)))
               AS starts_by_hour
    FROM weather_starts
    WHERE zone_id IS NOT NULL AND weather_id IS NOT NULL
    GROUP BY zone, weather)
SELECT coalesce(obs.zone, st.zone) AS zone_id, coalesce(obs.weather, st.weather) AS weather_id,
       ifNull(obs.seconds, 0) AS seconds, ifNull(obs.captures, 0) AS captures,
       ifNull(st.starts, 0) AS starts,
       if(st.zone IS NULL, arrayResize([toUInt64(0)], 24), st.starts_by_hour) AS starts_by_hour
FROM obs FULL OUTER JOIN st ON obs.zone = st.zone AND obs.weather = st.weather
ORDER BY zone_id, weather_id
"""

# Every capture whose weather rows the query above read.
CAPTURES_SQL = """
SELECT capture_id
FROM (SELECT DISTINCT capture_id FROM weather
      WHERE zone_id IS NOT NULL AND weather_id IS NOT NULL)
ORDER BY capture_id
"""


@dataclass(frozen=True)
class WeatherSeen:
    seconds: int
    captures: int
    starts: int
    starts_by_hour: tuple[int, ...]


def load_weather_by_zone(
    path: Path = WEATHER_BY_ZONE_FILE,
) -> dict[int, dict[int, WeatherSeen]]:
    """{zone id: {weather id: WeatherSeen}} from the exported result of WEATHER_BY_ZONE_SQL."""
    with open(path, encoding="utf-8") as file:
        result = json.load(file)

    expected = [
        "zone_id",
        "weather_id",
        "seconds",
        "captures",
        "starts",
        "starts_by_hour",
    ]
    if result["columns"] != expected:
        raise ValueError(f"{path}: columns {result['columns']}, expected {expected}")

    zones: dict[int, dict[int, WeatherSeen]] = {}
    for zone, weather, seconds, captures, starts, by_hour in result["rows"]:
        if len(by_hour) != 24:
            raise ValueError(
                f"{path}: zone {zone} weather {weather} has {len(by_hour)} hours"
            )
        zones.setdefault(int(zone), {})[int(weather)] = WeatherSeen(
            int(seconds), int(captures), int(starts), tuple(int(n) for n in by_hour)
        )
    return zones


def load_capture_ids(path: Path = CAPTURES_FILE) -> list[str]:
    with open(path, encoding="utf-8") as file:
        return [line.strip() for line in file if line.strip()]
