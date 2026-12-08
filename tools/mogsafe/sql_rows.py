"""
Minimal text edits to the INSERT rows of sql/*.sql: change one value, add a row, remove a
row. Every other byte of the file stays as it is, so a diff shows only the real change.

    sql = SqlFile.from_file("sql/despoil_effects.sql")
    row = sql.find_one("despoil_effects", itemId=644)
    sql.set(row, "effectId", 146)
    sql.insert("despoil_effects", [880, 149], after=row, comment="Bone Chip, Defense Down")
    sql.save()

Rows are one statement per line, as LSB writes them:

    INSERT INTO `table` VALUES (1,'name',NULL,0x0A);  -- comment

(`VALUE`, `VALUES(` and an explicit column list are read too.) A table whose rows are
written as one multi-row INSERT is refused with MultiRowInsertError, as are statements
that span lines. Column names come from the file's CREATE TABLE.
"""

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from .common import MogsafeError, Raw


class MultiRowInsertError(MogsafeError):
    pass


INSERT = re.compile(
    r"INSERT\s+(?:IGNORE\s+)?INTO\s+`(?P<table>\w+)`\s*(?:\((?P<cols>[^)]*)\)\s*)?VALUES?\s*",
    re.I,
)
CREATE = re.compile(r"CREATE TABLE\s+(?:IF NOT EXISTS\s+)?`(?P<table>\w+)`\s*\(", re.I)
COLUMN = re.compile(r"^\s+`(?P<name>\w+)`\s")
TOKEN = re.compile(
    r"""
    '(?:[^'\\]|\\.|'')*'                     # string, with \x and '' escapes
    | NULL\b
    | 0x[0-9A-Fa-f]+
    | [+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?
    """,
    re.X | re.I,
)
ESCAPES = {"0": "\0", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a"}


def decode(raw):
    """The Python value of an SQL literal: str, int, float, None, or Raw for hex and expressions."""
    if raw[0] == "'":
        body = raw[1:-1]
        return re.sub(
            r"\\(.)|''", lambda m: ESCAPES.get(m[1], m[1]) if m[1] else "'", body
        )
    if raw.upper() == "NULL":
        return None
    if re.fullmatch(r"[+-]?\d+", raw):
        return int(raw)
    if re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", raw):
        return float(raw)
    return Raw(raw)  # 0x literal, @variable, expression


DECIMAL = re.compile(r"[+-]?\d+\.(\d+)")
INTEGER = re.compile(r"[+-]?\d+")
STRING_ESCAPES = {
    "\\": "\\\\",
    "'": "\\'",
    "\0": "\\0",
    "\n": "\\n",
    "\r": "\\r",
    "\x1a": "\\Z",
}


def _float(value, old):
    """
    A float literal that reads back as exactly `value`. It has at least the decimals of the
    literal it replaces (172.250 stays three), and more when the value needs them
    (0.25 over 0.5 is 0.25, not 0.2).
    """
    if not math.isfinite(value):
        raise MogsafeError(f"SQL has no literal for {value!r}")
    if old and INTEGER.fullmatch(old) and value.is_integer():
        return str(int(value))
    decimal = DECIMAL.fullmatch(old or "")
    shortest = repr(value)
    if not decimal and "e" not in shortest:
        return shortest
    for places in range(len(decimal[1]) if decimal else 1, 400):
        text = f"{value:.{places}f}"
        if float(text) == value:
            return text
    return shortest


def encode(value, old=None):
    """
    An SQL literal for a Python value, which decode() reads back as the same value. `old`
    is the literal it replaces, whose style a float follows where the value allows.
    """
    if isinstance(value, Raw):
        return str(value)
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return _float(value, old)
    if isinstance(value, str):
        return "'" + "".join(STRING_ESCAPES.get(ch, ch) for ch in value) + "'"
    raise MogsafeError(f"cannot write {value!r} as an SQL value; pass Raw('<sql>')")


@dataclass(eq=False)
class Row:
    """One INSERT line: parts alternate text and value tokens, [prefix, v0, sep, v1, ..., vN, suffix]."""

    table: str
    columns: list
    parts: list
    lineno: int  # 1-based, in the file as read; 0 for an added row

    @property
    def raw(self):
        return self.parts[1::2]

    @property
    def values(self):
        return [decode(token) for token in self.raw]

    def __getitem__(self, column):
        return decode(self.parts[1 + 2 * self._index(column)])

    def _index(self, column):
        if isinstance(column, int):
            return column
        try:
            return self.columns.index(column)
        except ValueError:
            raise MogsafeError(
                f"`{self.table}` has no column {column}; it has {self.columns}"
            ) from None

    def render(self):
        return "".join(self.parts)


def _expression_end(line, pos):
    """End of an expression value such as `@FLAG_A | @FLAG_B`: up to a top-level , or )."""
    depth, quote, end = 0, None, pos
    i = pos
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")" and depth == 0 or ch == "," and depth == 0 or ch == "\n":
            break
        elif ch == ")":
            depth -= 1
        i += 1
        if not ch.isspace():
            end = i
    return end


def parse_insert(line, columns_by_table, lineno, path):
    """A Row for a single-row INSERT line; MultiRowInsertError for a multi-row or multi-line one."""
    match = INSERT.match(line)
    table = match["table"]
    columns = (
        [c.strip().strip("`") for c in match["cols"].split(",")]
        if match["cols"]
        else columns_by_table.get(table)
    )
    pos = match.end()
    where = f"{path}:{lineno}"
    multi = MultiRowInsertError(
        f"{where}: `{table}` is written as a multi-row or multi-line INSERT; edit it by hand"
    )
    if line[pos : pos + 1] != "(":
        raise multi
    parts = [line[: pos + 1]]
    pos += 1
    while True:
        start = pos
        while line[pos : pos + 1] in (" ", "\t"):
            pos += 1
        if not line[pos:].strip():
            raise multi  # the statement continues on the next line
        token = TOKEN.match(line, pos)
        end = (
            token.end()
            if token and line[token.end() :].lstrip(" \t")[:1] in (",", ")")
            else _expression_end(line, pos)
        )
        if end == pos:
            raise MogsafeError(f"{where}: cannot read the value at column {pos + 1}")
        parts[-1] += line[start:pos]
        parts.append(line[pos:end])
        pos = end
        sep_start = pos
        while line[pos : pos + 1] in (" ", "\t"):
            pos += 1
        if not line[pos:].strip():
            raise multi
        if line[pos : pos + 1] == ",":
            pos += 1
            parts.append(line[sep_start:pos])
            continue
        if line[pos : pos + 1] == ")":
            pos += 1
            break
        raise MogsafeError(f"{where}: expected , or ) at column {pos + 1}")
    rest = line[pos:]
    if not rest.lstrip().startswith(";"):
        raise multi
    parts.append(line[sep_start:pos] + rest)
    if columns is not None and len(columns) != len(parts) // 2:
        raise MogsafeError(
            f"{where}: {len(parts) // 2} values for the {len(columns)} columns of `{table}`"
        )
    return Row(table, columns or [], parts, lineno)


@dataclass
class SqlFile:
    path: str
    items: list  # str (a line kept as it is) or Row; each ends with its newline
    columns: dict = field(default_factory=dict)
    # table: the error that refuses it (MultiRowInsertError, or a row it cannot read)
    refused: dict = field(default_factory=dict)

    @classmethod
    def from_text(cls, text, path="file.sql"):
        lines = text.splitlines(keepends=True)
        columns, current = {}, None
        for line in lines:
            create = CREATE.search(line)
            if create:
                current = columns.setdefault(create["table"], [])
                continue
            if current is not None:
                column = COLUMN.match(line)
                if column:
                    current.append(column["name"])
                elif line.lstrip().startswith(")"):
                    current = None
        sql = cls(path, [], columns)
        for lineno, line in enumerate(lines, 1):
            match = INSERT.match(line)
            if not match:
                sql.items.append(line)
                continue
            try:
                sql.items.append(parse_insert(line, columns, lineno, path))
            except MogsafeError as exc:
                # only this table is refused; the rest of the file stays editable
                sql.refused.setdefault(match["table"], exc)
                sql.items.append(line)
        return sql

    @classmethod
    def from_file(cls, path):
        return cls.from_text(Path(path).read_text(), str(path))

    def text(self):
        return "".join(
            item if isinstance(item, str) else item.render() for item in self.items
        )

    def save(self, path=None):
        Path(path or self.path).write_text(self.text())

    def rows(self, table):
        if table in self.refused:
            raise self.refused[table]
        return [
            item for item in self.items if isinstance(item, Row) and item.table == table
        ]

    def find(self, table, **where):
        """The rows whose columns equal the given values."""
        return [
            row
            for row in self.rows(table)
            if all(row[column] == value for column, value in where.items())
        ]

    def index(self, table, *columns):
        """
        {(values of the columns): [rows]}, for many lookups in a large table. Build it again
        after an edit that changes one of these columns or adds or removes rows.
        """
        out = {}
        for row in self.rows(table):
            out.setdefault(tuple(row[column] for column in columns), []).append(row)
        return out

    def find_one(self, table, **where):
        found = self.find(table, **where)
        if len(found) != 1:
            raise MogsafeError(
                f"{self.path}: {len(found)} rows of `{table}` match {where}, expected 1"
            )
        return found[0]

    def set(self, row, column, value):
        """Set one value of a row; return True when the text changed."""
        index = 1 + 2 * row._index(column)
        new = encode(value, row.parts[index])
        if new == row.parts[index]:
            return False
        if (
            row.parts[index][0] != "'"
            and new[0] != "'"
            and decode(new) == decode(row.parts[index])
        ):
            return False  # same number written differently: keep the file's spelling
        row.parts[index] = new
        return True

    def insert(self, table, values, after=None, comment=None):
        """
        Add a row after `after` (default: after the table's last row), written like that
        row. `values` is a list in column order or a dict by column name.
        """
        rows = self.rows(table)
        anchor = after or (rows[-1] if rows else None)
        if anchor is None:
            raise MogsafeError(
                f"{self.path}: `{table}` has no row to write the new one like"
            )
        if anchor.table != table:
            raise MogsafeError(f"insert into `{table}` after a row of `{anchor.table}`")
        if isinstance(values, dict):
            unknown = set(values) - set(anchor.columns)
            if unknown or len(values) != len(anchor.columns):
                raise MogsafeError(
                    f"`{table}` needs exactly the columns {anchor.columns}; got {sorted(values)}"
                )
            values = [values[column] for column in anchor.columns]
        if len(values) != len(anchor.raw):
            raise MogsafeError(
                f"`{table}` rows have {len(anchor.raw)} values; got {len(values)}"
            )
        parts = [anchor.parts[0]]
        for i, value in enumerate(values):
            if i:
                parts.append(",")
            parts.append(encode(value))
        ending = anchor.parts[-1][len(anchor.parts[-1].rstrip("\r\n")) :]
        parts.append(");" + (f"  -- {comment}" if comment else "") + ending)
        row = Row(table, anchor.columns, parts, 0)
        self.items.insert(self.items.index(anchor) + 1, row)
        return row

    def delete(self, row):
        self.items.remove(row)
