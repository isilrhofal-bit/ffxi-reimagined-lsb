"""
Query files and snapshots.

A change keeps its Mogsafe data in one directory:

    <change>/queries.toml          the queries, by name (written by hand)
    <change>/snapshots/<name>.json one snapshot per query (written by save_snapshot.py)
    <change>/citations.list        the capture ids behind the snapshots (written by cite.py)

Generators read snapshots only, so a regeneration needs no network. An agent fills the
snapshots through the Mogsafe MCP tool; refresh.py lists what to run (see README.md).

The SQL an agent runs is the query wrapped so that every result carries, in its first
columns, the archive state it was read at and a hash of the SQL it came from:

    SELECT __v.*, __q.*
    FROM (SELECT '<hash>' AS mogsafe_query, count() AS mogsafe_captures, ...) AS __v
    LEFT JOIN (SELECT *, rowNumberInAllBlocks() + 1 AS mogsafe_row FROM (<query>)) AS __q
    ON 1 = 1 ORDER BY __q.mogsafe_row

The LEFT JOIN keeps one row, with mogsafe_row NULL, when the query returns none, so even
an empty page records its state. mogsafe_row keeps the query's own row order.
"""

import datetime
import hashlib
import json
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .common import MogsafeError

QUERY_FILE = "queries.toml"
SNAPSHOT_DIR = "snapshots"
SNAPSHOT_FORMAT = 2

# Mogsafe's query tool returns at most this many rows and sets "truncated" beyond it.
ROW_LIMIT = 10000

# The archive state: the number of captures, the newest capture's end and its release.
STATE_COLUMNS = [
    "mogsafe_query",
    "mogsafe_captures",
    "mogsafe_last_capture_ms",
    "mogsafe_latest_release",
]
ROW_COLUMN = "mogsafe_row"
STATE_SQL = (
    "SELECT '{hash}' AS mogsafe_query, count() AS mogsafe_captures, "
    "max(end_ms) AS mogsafe_last_capture_ms, "
    "argMax(release, end_ms) AS mogsafe_latest_release FROM captures"
)


def _mask(sql):
    """
    The SQL with string literals, quoted names and comments blanked, and the paren depth
    of each character, so clauses can be matched at the outer level only.
    """
    out, depth, i = [], [], 0
    level = 0
    while i < len(sql):
        ch = sql[i]
        if ch in "'\"`":
            end = i + 1
            while end < len(sql) and sql[end] != ch:
                end += 2 if sql[end] == "\\" else 1
            end = min(end + 1, len(sql))
            out.append(" " * (end - i))
            depth.extend([level] * (end - i))
            i = end
            continue
        if sql.startswith("--", i) or sql.startswith("#", i):
            end = sql.find("\n", i)
            end = len(sql) if end < 0 else end
            out.append(" " * (end - i))
            depth.extend([level] * (end - i))
            i = end
            continue
        if sql.startswith("/*", i):
            end = sql.find("*/", i + 2)
            end = len(sql) if end < 0 else end + 2
            out.append(" " * (end - i))
            depth.extend([level] * (end - i))
            i = end
            continue
        if ch == "(":
            level += 1
        out.append(ch)
        depth.append(level)
        if ch == ")":
            level -= 1
        i += 1
    return "".join(out), depth


def _outer(sql):
    """The SQL with everything inside parentheses, strings and comments blanked."""
    masked, depth = _mask(sql)
    return "".join(
        ch if level == 0 and ch not in "()" else " " for ch, level in zip(masked, depth)
    )


OUTER_ORDER_BY = re.compile(r"\bORDER\s+BY\b", re.I)
# A LIMIT or OFFSET clause at the very end (LIMIT n BY col, ClickHouse's per-group limit,
# ends in a column and is not matched).
TRAILING_LIMIT = re.compile(
    r"\b(?:LIMIT\s+\d+(?:\s*,\s*\d+)?(?:\s+OFFSET\s+\d+)?(?:\s+WITH\s+TIES)?"
    r"|OFFSET\s+\d+(?:\s+ROWS?)?(?:\s+FETCH\s+\w+\s+\d+\s+ROWS?\s+(?:ONLY|WITH\s+TIES))?)"
    r"\s*;?\s*$",
    re.I,
)


@dataclass
class Query:
    name: str
    sql: str
    page_size: int | None = None  # set when the result can exceed ROW_LIMIT rows
    max_age_days: int | None = None  # refresh.py lists the snapshot once it is older
    cite: bool = True  # False for lookup tables (names) that carry no capture ids

    @property
    def sql_sha256(self):
        return hashlib.sha256(self.sql.encode()).hexdigest()

    def page_sql(self, page):
        """The query for one page: the SQL itself, or with LIMIT/OFFSET appended."""
        if self.page_size is None:
            if page != 0:
                raise MogsafeError(
                    f"query {self.name} is not paged; there is only page 0"
                )
            return self.sql
        body = self.sql.rstrip().rstrip(";").rstrip()
        return f"{body}\nLIMIT {self.page_size} OFFSET {page * self.page_size}"

    def page_hash(self, page):
        """The hash the wrapped SQL of this page returns in mogsafe_query."""
        return hashlib.sha256(self.page_sql(page).encode()).hexdigest()[:16]

    def run_sql(self, page):
        """The SQL an agent runs for one page: the page query wrapped with the archive state."""
        inner = self.page_sql(page).rstrip().rstrip(";").rstrip()
        return (
            "SELECT __v.*, __q.*\n"
            f"FROM ({STATE_SQL.format(hash=self.page_hash(page))}) AS __v\n"
            f"LEFT JOIN (SELECT *, rowNumberInAllBlocks() + 1 AS {ROW_COLUMN} FROM (\n"
            f"{inner}\n"
            f")) AS __q ON 1 = 1\n"
            f"ORDER BY __q.{ROW_COLUMN}"
        )


@dataclass
class Snapshot:
    query: str
    sql: str
    sql_sha256: str
    queried_at: str  # UTC, ISO 8601, of page 0
    mogsafe_version: dict  # the archive state page 0 was read at
    columns: list
    rows: list
    page_size: int | None = None
    # per page: queried_at, mogsafe_version (the state that page was read at), rows
    pages: list = field(default_factory=list)
    complete: bool = True

    def records(self):
        """The rows as dicts keyed by column name."""
        return [dict(zip(self.columns, row)) for row in self.rows]

    @property
    def version_changed_between_pages(self):
        return any(
            page["mogsafe_version"] != self.mogsafe_version for page in self.pages
        )

    def to_json(self):
        """
        JSON with one row per line, so a refreshed snapshot diffs row by row.
        """
        head = {
            "format": SNAPSHOT_FORMAT,
            "query": self.query,
            "sql": self.sql,
            "sql_sha256": self.sql_sha256,
            "queried_at": self.queried_at,
            "mogsafe_version": self.mogsafe_version,
            "page_size": self.page_size,
            "pages": self.pages,
            "complete": self.complete,
            "columns": self.columns,
        }
        lines = ["{"]
        for key, value in head.items():
            lines.append(f"  {json.dumps(key)}: {json.dumps(value, sort_keys=True)},")
        if self.rows:
            lines.append('  "rows": [')
            lines.extend(f"    {json.dumps(row)}," for row in self.rows)
            lines[-1] = lines[-1].rstrip(",")
            lines.append("  ]")
        else:
            lines.append('  "rows": []')
        lines.append("}")
        return "\n".join(lines) + "\n"

    @classmethod
    def from_json(cls, text, what="snapshot"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise MogsafeError(f"{what}: not JSON ({exc})") from exc
        if not isinstance(data, dict) or data.get("format") != SNAPSHOT_FORMAT:
            found = data.get("format") if isinstance(data, dict) else None
            raise MogsafeError(
                f"{what}: format {found!r}, this tool reads {SNAPSHOT_FORMAT}; save it again"
            )
        try:
            snapshot = cls(
                query=data["query"],
                sql=data["sql"],
                sql_sha256=data["sql_sha256"],
                queried_at=data["queried_at"],
                mogsafe_version=data["mogsafe_version"],
                columns=data["columns"],
                rows=data["rows"],
                page_size=data["page_size"],
                pages=data["pages"],
                complete=data["complete"],
            )
        except KeyError as exc:
            raise MogsafeError(
                f"{what}: no {exc.args[0]!r} key; save it again"
            ) from None
        _check_rows(snapshot.columns, snapshot.rows, what)
        return snapshot


def _check_rows(columns, rows, what):
    if not isinstance(columns, list) or not isinstance(rows, list):
        raise MogsafeError(f"{what}: columns and rows must be lists")
    for number, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(columns):
            raise MogsafeError(
                f"{what}: row {number} is not a list of {len(columns)} values"
            )


def parse_tool_result(text, what="tool output"):
    """
    The {columns, rows, truncated} object from the query tool's output. Accepts the
    output as the MCP tool shows it ({"result": "<JSON string>"}), as Claude Code saves
    an oversized one to a file (the same), or the inner object itself.
    """
    if text.lstrip().startswith("Error"):
        raise MogsafeError(
            f"{what}: the tool returned an error, not rows: {text.strip()[:300]}"
        )
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MogsafeError(f"{what}: not JSON ({exc})") from exc
    if isinstance(data, dict) and "result" in data:
        data = data["result"]
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError as exc:
                raise MogsafeError(
                    f"{what}: the tool returned an error, not rows: {data[:300]}"
                ) from exc
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("columns"), list)
        or not isinstance(data.get("rows"), list)
    ):
        raise MogsafeError(
            f"{what}: no columns and rows; is it the output of the Mogsafe query tool?"
        )
    _check_rows(data["columns"], data["rows"], what)
    return data


def split_state(result, what="result"):
    """
    (query hash, archive state, columns, rows) of a wrapped result: the state columns
    and mogsafe_row removed, and the placeholder row of an empty result dropped.
    """
    columns = result["columns"]
    width = len(STATE_COLUMNS)
    if columns[:width] != STATE_COLUMNS or columns[-1:] != [ROW_COLUMN]:
        raise MogsafeError(
            f"{what}: no archive state columns; run the SQL refresh.py prints, exactly as printed"
        )
    rows = result["rows"]
    if not rows:
        raise MogsafeError(f"{what}: no rows, not even the archive state row")
    states = {tuple(row[:width]) for row in rows}
    if len(states) != 1:
        raise MogsafeError(f"{what}: rows carry different archive states")
    state = rows[0][:width]
    version = {
        "captures": state[1],
        "last_capture_ms": state[2],
        "latest_release": state[3],
    }
    data = [row[width:-1] for row in rows if row[-1] not in (None, 0)]
    return state[0], version, columns[width:-1], data


def utc_now():
    return (
        datetime.datetime.now(datetime.UTC)
        .replace(microsecond=0)
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )


def _typed(path, name, entry, key, kind, default):
    value = entry.get(key, default)
    # bool is an int in Python; neither may stand in for the other here
    if value is not default and (
        not isinstance(value, kind) or (kind is int and isinstance(value, bool))
    ):
        raise MogsafeError(
            f"{path}: query {name}: {key} must be {kind.__name__}, got {value!r}"
        )
    return value


class Change:
    """One change's query file and snapshots."""

    def __init__(self, directory):
        self.dir = Path(directory).resolve()
        self.name = self.dir.name
        path = self.dir / QUERY_FILE
        try:
            spec = tomllib.loads(path.read_text())
        except OSError as exc:
            raise MogsafeError(f"{path}: cannot read the query file ({exc})") from exc
        except tomllib.TOMLDecodeError as exc:
            raise MogsafeError(f"{path}: {exc}") from exc
        unknown = set(spec) - {"queries"}
        if unknown or not isinstance(spec.get("queries", {}), dict):
            raise MogsafeError(
                f"{path}: queries go under [queries.<name>]; found {sorted(spec)}"
            )
        self.queries = {}
        for name, entry in spec.get("queries", {}).items():
            if not isinstance(entry, dict):
                raise MogsafeError(f"{path}: queries.{name} must be a table")
            extra = set(entry) - {"sql", "page_size", "max_age_days", "cite"}
            if extra or "sql" not in entry:
                raise MogsafeError(
                    f"{path}: query {name} needs sql and may have page_size, max_age_days, cite; got {sorted(entry)}"
                )
            sql = _typed(path, name, entry, "sql", str, None).strip()
            page_size = _typed(path, name, entry, "page_size", int, None)
            max_age_days = _typed(path, name, entry, "max_age_days", int, None)
            cite = _typed(path, name, entry, "cite", bool, True)
            if max_age_days is not None and max_age_days < 0:
                raise MogsafeError(f"{path}: query {name}: max_age_days is negative")
            if page_size is not None:
                if not 0 < page_size <= ROW_LIMIT:
                    raise MogsafeError(
                        f"{path}: query {name}: page_size must be 1..{ROW_LIMIT}"
                    )
                outer = _outer(sql)
                if not OUTER_ORDER_BY.search(outer):
                    raise MogsafeError(
                        f"{path}: query {name} is paged and needs an outer ORDER BY on a unique key, or pages overlap"
                    )
                if TRAILING_LIMIT.search(outer):
                    raise MogsafeError(
                        f"{path}: query {name} is paged, so its SQL may not end in LIMIT or OFFSET; the pages add their own"
                    )
            self.queries[name] = Query(name, sql, page_size, max_age_days, cite)
        if not self.queries:
            raise MogsafeError(f"{path}: no queries")

    def query(self, name):
        try:
            return self.queries[name]
        except KeyError:
            raise MogsafeError(
                f"{self.dir / QUERY_FILE}: no query {name}; it has {sorted(self.queries)}"
            ) from None

    def snapshot_path(self, name):
        return self.dir / SNAPSHOT_DIR / f"{name}.json"

    def read_snapshot(self, name):
        """The snapshot as stored, or None when there is none; no freshness check."""
        path = self.snapshot_path(name)
        if not path.exists():
            return None
        return Snapshot.from_json(path.read_text(), str(path))

    def load(self, name):
        """
        The snapshot a generator may use: present, complete, and taken with the query's
        current SQL. Age is not checked here; refresh.py reports it.
        """
        query = self.query(name)
        snapshot = self.read_snapshot(name)
        problem = self._problem(query, snapshot, check_age=False)
        if problem:
            raise MogsafeError(
                f"{self.dir}: snapshot {name}: {problem}; run tools/mogsafe/refresh.py {self.dir}"
            )
        return snapshot

    def _problem(self, query, snapshot, check_age=True, now=None):
        if snapshot is None:
            return "missing"
        if snapshot.sql_sha256 != query.sql_sha256:
            return "the SQL in queries.toml changed"
        if snapshot.page_size != query.page_size:
            return "page_size changed"
        if not snapshot.complete:
            return f"incomplete, next page {len(snapshot.pages)}"
        if check_age and query.max_age_days is not None:
            now = now or datetime.datetime.now(datetime.UTC)
            taken = datetime.datetime.strptime(
                snapshot.queried_at, "%Y-%m-%dT%H:%M:%SZ"
            ).replace(tzinfo=datetime.UTC)
            age = (now - taken).days
            if age > query.max_age_days:
                return f"{age} days old, max_age_days is {query.max_age_days}"
        return None

    def status(self, now=None):
        """(query, problem or None, next page) for every query."""
        out = []
        for query in self.queries.values():
            try:
                snapshot = self.read_snapshot(query.name)
            except MogsafeError as exc:
                out.append((query, f"unreadable ({exc})", 0))
                continue
            problem = self._problem(query, snapshot, now=now)
            next_page = (
                len(snapshot.pages)
                if problem and problem.startswith("incomplete")
                else 0
            )
            out.append((query, problem, next_page))
        return out

    def refresh_plan(self, include_fresh=False, now=None):
        """The text refresh.py prints: for each stale or missing query, what to run and save."""
        save = Path(__file__).resolve().parent / "save_snapshot.py"
        blocks = []
        for query, problem, next_page in self.status(now):
            if problem is None and not include_fresh:
                continue
            more = (
                f"Then the next page, until a page returns fewer than {query.page_size} rows "
                f"(refresh.py prints each).\n"
                if query.page_size is not None
                else ""
            )
            page = f" (page {next_page})" if query.page_size is not None else ""
            blocks.append(
                f"== {query.name}: {problem or 'fresh'}\n"
                f"Run mcp__mogsafe__query with sql{page}:\n"
                f"{query.run_sql(next_page)}\n"
                f"Save it (output on stdin, or --input <file Claude Code saved it to>):\n"
                f"  python3 -I {save} {self.dir} {query.name}\n"
                f"{more}"
            )
        if not blocks:
            return f"{self.name}: every snapshot is fresh.\n"
        count = f"{len(blocks)} quer{'y' if len(blocks) == 1 else 'ies'}"
        return f"{self.name}: {count} to run.\n\n" + "\n".join(blocks)

    def save_result(self, name, result, now=None):
        """
        Store one wrapped query tool result (parse_tool_result's object) as the snapshot,
        or as its next page, and return the snapshot. The page is the one whose SQL hash
        the result carries.
        """
        query = self.query(name)
        now = now or utc_now()
        if result.get("truncated"):
            raise MogsafeError(
                f"{name}: Mogsafe cut the result at {ROW_LIMIT} rows; set page_size (at most {ROW_LIMIT}) "
                f"for it in queries.toml and save it page by page"
            )
        got_hash, version, columns, rows = split_state(result, name)
        try:
            existing = self.read_snapshot(name)
        except MogsafeError:
            existing = None  # unreadable (an older format): replaced from page 0
        in_progress = (
            existing is not None
            and not existing.complete
            and existing.sql_sha256 == query.sql_sha256
            and existing.page_size == query.page_size
        )
        page = len(existing.pages) if in_progress else 0
        if got_hash != query.page_hash(page):
            if page and got_hash == query.page_hash(0):
                page, in_progress = 0, False  # starting over
            else:
                raise MogsafeError(
                    f"{name}: this result is not from the SQL refresh.py prints for page {page} "
                    f"of the current queries.toml; run refresh.py and copy its SQL exactly"
                )
        page_info = {"queried_at": now, "mogsafe_version": version, "rows": len(rows)}
        if query.page_size is None:
            snapshot = Snapshot(
                name,
                query.sql,
                query.sql_sha256,
                now,
                version,
                columns,
                rows,
                None,
                [page_info],
                True,
            )
        else:
            if len(rows) > query.page_size:
                raise MogsafeError(
                    f"{name}: {len(rows)} rows for a page of {query.page_size}"
                )
            if page == 0:
                snapshot = Snapshot(
                    name,
                    query.sql,
                    query.sql_sha256,
                    now,
                    version,
                    columns,
                    [],
                    query.page_size,
                    [],
                    False,
                )
            else:
                snapshot = existing
                if columns != snapshot.columns:
                    raise MogsafeError(
                        f"{name}: page {page} has columns {columns}, page 0 had {snapshot.columns}"
                    )
            snapshot.rows = snapshot.rows + rows
            snapshot.pages = snapshot.pages + [page_info]
            snapshot.complete = len(rows) < query.page_size
        path = self.snapshot_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(snapshot.to_json())
        return snapshot
