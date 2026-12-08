"""
Query files and snapshots.

A change keeps its Mogsafe data in one directory:

    <change>/queries.toml          the queries, by name (written by hand)
    <change>/snapshots/<name>.json one snapshot per query (written by save_snapshot.py)
    <change>/citations.list        the capture ids behind the snapshots (written by cite.py)

Generators read snapshots only, so a regeneration needs no network. An agent fills the
snapshots through the Mogsafe MCP tool; refresh.py lists what to run (see README.md).
"""

import datetime
import hashlib
import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .common import MogsafeError

QUERY_FILE = "queries.toml"
SNAPSHOT_DIR = "snapshots"
SNAPSHOT_FORMAT = 1

# Mogsafe's query tool returns at most this many rows and sets "truncated" beyond it.
ROW_LIMIT = 10000

# The archive state a snapshot was taken at: the same figures the versions tool reports
# (captures summed over client versions, the newest capture, its release), in one short row.
VERSION_SQL = (
    "SELECT count() AS captures, max(end_ms) AS last_capture_ms, "
    "argMax(release, end_ms) AS latest_release FROM captures"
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
        """The SQL to run for one page: the query itself, or with LIMIT/OFFSET appended."""
        if self.page_size is None:
            if page != 0:
                raise MogsafeError(
                    f"query {self.name} is not paged; there is only page 0"
                )
            return self.sql
        return f"{self.sql.rstrip().rstrip(';').rstrip()}\nLIMIT {self.page_size} OFFSET {page * self.page_size}"


@dataclass
class Snapshot:
    query: str
    sql: str
    sql_sha256: str
    queried_at: str  # UTC, ISO 8601, of page 0
    mogsafe_version: dict  # VERSION_SQL's row at page 0
    columns: list
    rows: list
    page_size: int | None = None
    pages: list = field(
        default_factory=list
    )  # per page: queried_at, mogsafe_version, rows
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
        if data.get("format") != SNAPSHOT_FORMAT:
            raise MogsafeError(
                f"{what}: format {data.get('format')!r}, this tool reads {SNAPSHOT_FORMAT}"
            )
        return cls(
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
    return data


def parse_version(text):
    """
    The archive state as {captures, last_capture_ms, latest_release}, from either the
    output of VERSION_SQL through the query tool or the output of the versions tool.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MogsafeError(f"version: not JSON ({exc})") from exc
    if isinstance(data, dict) and isinstance(data.get("result"), str):
        data = json.loads(data["result"])
    if isinstance(data, dict) and "client_versions" in data:
        versions = data["client_versions"]
        if not versions:
            raise MogsafeError("version: the versions output lists no client versions")
        newest = max(versions, key=lambda v: v["last_ms"])
        return {
            "captures": sum(v["captures"] for v in versions),
            "last_capture_ms": newest["last_ms"],
            "latest_release": newest["release"],
        }
    if isinstance(data, dict) and data.get("columns") == [
        "captures",
        "last_capture_ms",
        "latest_release",
    ]:
        if len(data["rows"]) != 1:
            raise MogsafeError("version: the version query returned no row")
        return dict(zip(data["columns"], data["rows"][0]))
    raise MogsafeError(
        "version: neither the versions tool's output nor VERSION_SQL's result"
    )


def utc_now():
    return (
        datetime.datetime.now(datetime.UTC)
        .replace(microsecond=0)
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )


class Change:
    """One change's query file and snapshots."""

    def __init__(self, directory):
        self.dir = Path(directory).resolve()
        self.name = self.dir.name
        path = self.dir / QUERY_FILE
        try:
            spec = tomllib.loads(path.read_text())
        except FileNotFoundError as exc:
            raise MogsafeError(f"{path}: no query file") from exc
        except tomllib.TOMLDecodeError as exc:
            raise MogsafeError(f"{path}: {exc}") from exc
        unknown = set(spec) - {"queries"}
        if unknown:
            raise MogsafeError(
                f"{path}: unknown top-level keys {sorted(unknown)}; queries go under [queries.<name>]"
            )
        self.queries = {}
        for name, entry in spec.get("queries", {}).items():
            extra = set(entry) - {"sql", "page_size", "max_age_days", "cite"}
            if extra or "sql" not in entry:
                raise MogsafeError(
                    f"{path}: query {name} needs sql and may have page_size, max_age_days, cite; got {sorted(entry)}"
                )
            page_size = entry.get("page_size")
            if page_size is not None and not 0 < page_size <= ROW_LIMIT:
                raise MogsafeError(
                    f"{path}: query {name}: page_size must be 1..{ROW_LIMIT}"
                )
            if page_size is not None and "ORDER BY" not in entry["sql"].upper():
                raise MogsafeError(
                    f"{path}: query {name} is paged and needs an ORDER BY on a unique key, or pages overlap"
                )
            self.queries[name] = Query(
                name,
                entry["sql"].strip(),
                page_size,
                entry.get("max_age_days"),
                entry.get("cite", True),
            )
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
            snapshot = self.read_snapshot(query.name)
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
        try:
            shown = self.dir.relative_to(Path.cwd())
        except ValueError:
            shown = self.dir
        blocks = []
        for query, problem, next_page in self.status(now):
            if problem is None and not include_fresh:
                continue
            page_arg = f" --page {next_page}" if query.page_size is not None else ""
            more = (
                f"Then the next page, until a page returns fewer than {query.page_size} rows.\n"
                if query.page_size is not None
                else ""
            )
            blocks.append(
                f"== {query.name}: {problem or 'fresh'}\n"
                f"Run mcp__mogsafe__query with sql:\n"
                f"{query.page_sql(next_page)}\n"
                f"Save it (output on stdin, or --input <file Claude Code saved it to>):\n"
                f"  python3 -I tools/mogsafe/save_snapshot.py {shown} {query.name}{page_arg} --version <version>\n"
                f"{more}"
            )
        if not blocks:
            return f"{self.name}: every snapshot is fresh.\n"
        head = (
            f"{self.name}: {len(blocks)} quer{'y' if len(blocks) == 1 else 'ies'} to run.\n"
            f"First run mcp__mogsafe__query with sql:\n{VERSION_SQL}\n"
            f"and pass its output (a file path or the JSON itself) as --version.\n\n"
        )
        return head + "\n".join(blocks)

    def save_result(self, name, result, version, page=0, now=None):
        """
        Store one query tool result as the snapshot (or as page `page` of it) and
        return the snapshot. `result` is parse_tool_result's object, `version`
        parse_version's.
        """
        query = self.query(name)
        now = now or utc_now()
        rows = result["rows"]
        if result.get("truncated"):
            raise MogsafeError(
                f"{name}: Mogsafe cut the result at {ROW_LIMIT} rows; set page_size (at most {ROW_LIMIT}) "
                f"for it in queries.toml and save it page by page"
            )
        page_info = {"queried_at": now, "mogsafe_version": version, "rows": len(rows)}
        if query.page_size is None:
            if page != 0:
                raise MogsafeError(f"{name} is not paged; save it without --page")
            snapshot = Snapshot(
                name,
                query.sql,
                query.sql_sha256,
                now,
                version,
                result["columns"],
                rows,
                None,
                [page_info],
                True,
            )
        else:
            if len(rows) > query.page_size:
                raise MogsafeError(
                    f"{name}: {len(rows)} rows for a page of {query.page_size}; run the page SQL refresh.py prints, with its LIMIT"
                )
            if page == 0:
                snapshot = Snapshot(
                    name,
                    query.sql,
                    query.sql_sha256,
                    now,
                    version,
                    result["columns"],
                    [],
                    query.page_size,
                    [],
                    False,
                )
            else:
                snapshot = self.read_snapshot(name)
                if (
                    snapshot is None
                    or snapshot.complete
                    or snapshot.sql_sha256 != query.sql_sha256
                    or snapshot.page_size != query.page_size
                ):
                    raise MogsafeError(
                        f"{name}: no paging in progress for this SQL; start again at page 0"
                    )
                if page != len(snapshot.pages):
                    raise MogsafeError(
                        f"{name}: page {page} given, the next page to save is {len(snapshot.pages)}"
                    )
                if result["columns"] != snapshot.columns:
                    raise MogsafeError(
                        f"{name}: page {page} has columns {result['columns']}, page 0 had {snapshot.columns}"
                    )
            snapshot.rows = snapshot.rows + rows
            snapshot.pages = snapshot.pages + [page_info]
            snapshot.complete = len(rows) < query.page_size
        path = self.snapshot_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(snapshot.to_json())
        return snapshot
