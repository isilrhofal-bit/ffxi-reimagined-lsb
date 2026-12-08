"""
Minimal text edits to data/zones/*/mobs.yaml: set or delete one key of one mob, keeping
every other line, comment and the key order as they are.

The edited lines' alignment run is re-aligned with tools/yaml/format.py's own `align`
(loaded from that file, which itself needs ruamel.yaml to import), so an edited file
that passed `format.py --check` still passes it.

    doc = MobsYaml.from_file(path)
    doc.set(16793619, ["level"], [36, 39])                           # a spawn, by id
    doc.set("Coastal_Opo-opo", ["attributes", "spawn", "respawn"], 180)  # a template
    doc.save(path)

A mob given as an int (or a string of digits) is a spawn id under `spawns:`; another
string is a template name under `templates:`. Missing keys on the path are created at the
end of their parent mapping. Paths go through mappings only, not through lists.
"""

import ast
import re
from collections import namedtuple
from pathlib import Path

from .common import REPO_ROOT, MogsafeError, Raw

FORMAT_PY = REPO_ROOT / "tools" / "yaml" / "format.py"
_ALIGN_NAMES = (
    "NUMBER",
    "split_comment",
    "KV",
    "parse_kv",
    "flow_cells",
    "align_flow",
    "align",
)


def _load_align():
    """format.py's alignment functions, without importing format.py (it exits without ruamel)."""
    tree = ast.parse(FORMAT_PY.read_text(), str(FORMAT_PY))
    body = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in _ALIGN_NAMES:
            body.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in _ALIGN_NAMES for t in node.targets
        ):
            body.append(node)
    namespace = {"re": re, "namedtuple": namedtuple}
    exec(
        compile(ast.Module(body=body, type_ignores=[]), str(FORMAT_PY), "exec"),
        namespace,
    )
    missing = [name for name in _ALIGN_NAMES if name not in namespace]
    if missing:
        raise MogsafeError(
            f"{FORMAT_PY}: no longer defines {missing}; update tools/mogsafe/mobs_yaml.py"
        )
    return namespace


_FMT = _load_align()
align = _FMT["align"]
parse_kv = _FMT["parse_kv"]
split_comment = _FMT["split_comment"]

PLAIN = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")
RESERVED = {"true", "false", "null", "yes", "no", "on", "off", "y", "n", "~"}
KEY = re.compile(
    r"^(?P<key>'[^']*'|\"[^\"]*\"|[^\s'\"#][^:#]*?):(?:\s+(?P<value>.*))?$"
)


def render(value):
    """A Python value as format.py writes it: flow lists, plain strings where YAML allows."""
    if isinstance(value, Raw):
        return str(value)
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        if PLAIN.match(value) and value.lower() not in RESERVED:
            return value
        return "'" + value.replace("'", "''") + "'"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(render(item) for item in value) + "]"
    raise MogsafeError(
        f"cannot write {value!r} as a mobs.yaml value; pass Raw('<yaml>')"
    )


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _key(line):
    """(key, inline value or None) of a mapping line, or None for anything else."""
    stripped = line.lstrip(" ")
    if not stripped or stripped.startswith("#") or stripped.startswith("- "):
        return None
    code, _ = split_comment(stripped)
    match = KEY.match(code)
    if not match:
        return None
    key = match["key"]
    if key[0] in "'\"":
        key = key[1:-1]
    return key, match["value"] or None


class MobsYaml:
    def __init__(self, text, path="mobs.yaml"):
        self.lines = text.split("\n")
        self.path = path
        self._mobs = {}  # section: {mob: line}; cleared when lines are added or removed

    @classmethod
    def from_file(cls, path):
        return cls(Path(path).read_text(), str(path))

    def text(self):
        return "\n".join(self.lines)

    def save(self, path=None):
        Path(path or self.path).write_text(self.text())

    # -- structure ------------------------------------------------------------

    def _block_last(self, start):
        """The last non-blank line inside the block opened at line `start`."""
        indent = _indent(self.lines[start])
        last = start
        for i in range(start + 1, len(self.lines)):
            line = self.lines[i]
            if not line.strip():
                continue
            if _indent(line) <= indent:
                break
            last = i
        return last

    def _children(self, start):
        """{key: line} of the mapping directly inside the block at `start` (-1: the document)."""
        indent = -1 if start < 0 else _indent(self.lines[start])
        end = len(self.lines) - 1 if start < 0 else self._block_last(start)
        child_indent = None
        out = {}
        for i in range(start + 1, end + 1):
            line = self.lines[i]
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if _indent(line) <= indent:
                break
            if child_indent is None:
                child_indent = _indent(line)
            if _indent(line) != child_indent:
                continue
            parsed = _key(line)
            if parsed:
                out.setdefault(parsed[0], i)
        return out, child_indent

    def _mob_line(self, mob, section):
        if section is None:
            section = (
                "spawns" if isinstance(mob, int) or str(mob).isdigit() else "templates"
            )
        if section not in self._mobs:
            top, _ = self._children(-1)
            if section not in top:
                raise MogsafeError(f"{self.path}: no {section}: section")
            self._mobs[section] = self._children(top[section])[0]
        line = self._mobs[section].get(str(mob))
        if line is None:
            raise MogsafeError(f"{self.path}: no mob {mob} under {section}:")
        return line

    def _find(self, mob, path, section):
        """
        (line of the deepest key found, keys of the path not found). A key on the way that
        holds a value (`key: 300`, `key: {}`) has no mapping below it to go into, so it is
        refused: adding children under it would make invalid YAML.
        """
        line = self._mob_line(mob, section)
        for depth, key in enumerate(path):
            parsed = _key(self.lines[line])
            if parsed and parsed[1] is not None:
                raise MogsafeError(
                    f"{self.path}:{line + 1}: {parsed[0]} holds the value {parsed[1]}, "
                    f"not a mapping, so it has no {'.'.join(map(str, path[depth:]))}"
                )
            children, _ = self._children(line)
            if key not in children:
                return line, list(path[depth:])
            line = children[key]
        return line, []

    # -- edits ----------------------------------------------------------------

    def get(self, mob, path, section=None):
        """The value text of the key, or None when the key is missing."""
        line, missing = self._find(mob, path, section)
        if missing:
            return None
        return _key(self.lines[line])[1]

    def set(self, mob, path, value, section=None):
        """Set the key to `value`; return True when the text changed."""
        if not path:
            raise MogsafeError("give a key path inside the mob")
        text = render(value)
        line, missing = self._find(mob, path, section)
        if not missing:
            old = self.lines[line]
            key, current = _key(old)
            if current is None and self._block_last(line) != line:
                raise MogsafeError(
                    f"{self.path}:{line + 1}: {key} holds a block, not a value"
                )
            code, comment = split_comment(old.lstrip(" "))
            before = list(self.lines)
            self.lines[line] = (
                " " * _indent(old)
                + code[: code.index(":")]
                + ": "
                + text
                + (" " + comment if comment else "")
            )
            self._realign([line])
            return self.lines != before
        _, child_indent = self._children(line)
        indent = (
            child_indent if child_indent is not None else _indent(self.lines[line]) + 2
        )
        at = self._block_last(line) + 1
        added = []
        for depth, key in enumerate(missing):
            last = depth == len(missing) - 1
            added.append(
                " " * (indent + 2 * depth) + key + (": " + text if last else ":")
            )
        self.lines[at:at] = added
        self._mobs.clear()
        self._realign(range(at, at + len(added)))
        return True

    def delete(self, mob, path, section=None):
        """
        Remove the key (and its block); return True when it was there. A parent mapping
        left empty is removed too, so no `key:` with nothing under it (a null) remains.
        """
        line, missing = self._find(mob, path, section)
        if missing:
            return False
        last = self._block_last(line)
        del self.lines[line : last + 1]
        self._mobs.clear()
        self._realign([line - 1, line] if line < len(self.lines) else [line - 1])
        if len(path) > 1:
            parent, _ = self._find(mob, path[:-1], section)
            if not self._children(parent)[0]:
                self.delete(mob, path[:-1], section)
        return True

    def _realign(self, changed):
        """Re-align each alignment run (format.py's unit) that holds a changed line."""
        done = set()
        for index in sorted(changed, reverse=True):
            if index < 0 or index >= len(self.lines) or index in done:
                continue
            kv = parse_kv(self.lines[index])
            if kv is None:
                continue
            start = end = index
            while (
                start > 0
                and (prev := parse_kv(self.lines[start - 1]))
                and prev.keycol == kv.keycol
            ):
                start -= 1
            while (
                end + 1 < len(self.lines)
                and (nxt := parse_kv(self.lines[end + 1]))
                and nxt.keycol == kv.keycol
            ):
                end += 1
            self.lines[start : end + 1] = align(
                "\n".join(self.lines[start : end + 1])
            ).split("\n")
            done.update(range(start, end + 1))
