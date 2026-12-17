# Mogsafe tool

Shared plumbing for changes that take retail data from [Mogsafe](https://mogsafe.sruon.dev)
and write it into LSB data: mob levels, respawns, HP, spell and TP move lists, immunities,
delays, traits, shops, fishing areas, despoil effects, desynthesis recipes. It does four
things, and each change's generator uses all of them:

1. **Query files**: each change declares its Mogsafe queries by name.
2. **Snapshots**: each query result is committed as a JSON file holding the SQL, the date,
   the Mogsafe archive state and the rows. Generators read only snapshots, so a regeneration
   is reproducible offline.
3. **Citations**: the capture ids behind the snapshots, the `Mogsafe-Captures:` commit trailer
   and the [MOGSAFE.md](../../MOGSAFE.md) line that Mogsafe's terms require.
4. **Writers**: minimal text edits to `data/zones/*/mobs.yaml` and to the rows of `sql/*.sql`,
   so a diff shows only the values that changed.

All scripts are standard-library Python 3.11 or newer. Run them as `python3 -I <script>` from
the repository root.

## Why queries go through an agent

Mogsafe's query server (`https://scholar.sruon.dev/mcp`) requires an OAuth login. A script
gets HTTP 401 without one. Claude Code holds that login for its `mogsafe` MCP server, so the
queries are run there, by an agent using the `mcp__mogsafe__query` tool. This tool only reads
and writes the files that come out of those queries. It needs no credential and never
connects to Mogsafe itself.

## A change's directory

```
<change>/queries.toml           the queries (written by hand)
<change>/snapshots/<name>.json  one per query (written by save_snapshot.py)
<change>/citations.list         the capture ids (written by cite.py)
```

Put it beside the generator, for example `tools/mogsafe_levels/`. `tools/mogsafe/example/` is a
complete one, made through the MCP tool, which the tests read.

### queries.toml

```toml
[queries.level_gaps]
sql = """
SELECT gap_id, zone_id, subject, mob_ids, item, lsb_says, retail_says,
       arrayDistinct(arrayMap(e -> e.capture_id, evidence)) AS capture_ids
FROM gaps
WHERE check = 'level'
ORDER BY gap_id
"""
page_size = 5000     # optional: when the result can exceed 10,000 rows
max_age_days = 30    # optional: refresh.py lists the snapshot as stale after this
cite = true          # optional: false for lookup tables (names) with no capture ids
```

The keys are `sql` (required), `page_size`, `max_age_days` and `cite`.

## The SQL an agent runs

refresh.py does not print the query as written. It prints it wrapped, so that every result
also carries, in extra columns, the archive state it was read at and a hash of the SQL it
came from:

```sql
SELECT __v.*, __q.*
FROM (SELECT '<hash>' AS mogsafe_query, count() AS mogsafe_captures,
             max(end_ms) AS mogsafe_last_capture_ms,
             argMax(release, end_ms) AS mogsafe_latest_release FROM captures) AS __v
LEFT JOIN (SELECT *, rowNumberInAllBlocks() + 1 AS mogsafe_row FROM (
<the query, with the page's LIMIT/OFFSET>
)) AS __q ON 1 = 1
ORDER BY __q.mogsafe_row
```

- The state is read in the same query as the rows, so each page records the state that it
  actually saw.
- The LEFT JOIN keeps one row, with `mogsafe_row` NULL, when the query returns none, so an
  empty page records its state too.
- `mogsafe_row` keeps the query's own row order.
- `save_snapshot.py` removes these columns. It refuses a result without them, or whose hash
  is not the one of the next page of the current queries.toml. A result from different
  SQL, from an older queries.toml, or from the wrong page is therefore refused, and the
  hash tells which page a result is.
- The state is: `captures`, the number of captures in the archive; `last_capture_ms`, the
  newest capture's end; and `latest_release`, that capture's release.

## Result size and paging

- Mogsafe returns at most 10,000 rows per query. Beyond that it sets `"truncated": true`, and
  `save_snapshot.py` refuses the result.
- Set `page_size` for such a query. The query then needs an outer `ORDER BY` on a unique key,
  and it must not end in `LIMIT` or `OFFSET`. Each page appends
  `LIMIT <page_size> OFFSET <page * page_size>`. The snapshot is complete when a page returns
  fewer rows than `page_size`. A full last page is followed by one empty page.
- Claude Code shows a small result inline in the conversation. A larger result is written to
  a file instead: 60,078 characters already went to a file, and the exact limit is not
  documented. The tool's message gives that file's path
  (`~/.claude/projects/<project>/tool-results/mcp-mogsafe-query-<n>.txt`), and
  `save_snapshot.py --input <path>` reads it as it is. Paging is therefore needed only for the
  10,000-row limit, not for size.
- The archive grows while you page: new captures arrive every few minutes. Each page records
  the state it was read at. If the state differs between pages, `save_snapshot.py` warns and
  the snapshot's `pages` show it. Rows at page boundaries can then be missing or repeated, so
  save again from page 0 when that matters. A query split by a column (for example one query
  per zone range) is not affected.

## The agent workflow

1. **List what to run:**

   ```sh
   python3 -I tools/mogsafe/refresh.py <change dir>          # stale or missing only
   python3 -I tools/mogsafe/refresh.py <change dir> --all    # every query
   ```

   For each listed query it prints the wrapped SQL of the next page to save and the save
   command, both with absolute paths. It exits with 3 when something is listed and 0 when all
   snapshots are fresh. A snapshot is stale when it is missing, unreadable, or incomplete,
   when its query's SQL or `page_size` changed, or when it is older than `max_age_days`. A
   generator's own `--refresh` flag prints `Change(<dir>).refresh_plan()`, the same text.

2. **Run each listed SQL** through `mcp__mogsafe__query` exactly as printed, and save the
   output:

   ```sh
   # small result, shown inline: pass the tool output on stdin
   python3 -I tools/mogsafe/save_snapshot.py <change dir> <query> <<'EOF'
   {"result":"{\"columns\": [...], \"rows\": [...], \"truncated\": false}"}
   EOF

   # large result, saved to a file by Claude Code
   python3 -I tools/mogsafe/save_snapshot.py <change dir> <query> --input <tool-results file>
   ```

   These are refused: a tool error (for example
   `Error executing tool query: DB::Exception: ...`), a truncated result, a result whose hash
   is not that of the next page, and a page with more rows than `page_size`.

3. **Run refresh.py again** for the next page of a paged query, until it prints
   `every snapshot is fresh`.

4. **Regenerate** offline from the snapshots, then cite and commit:

   ```sh
   python3 -I tools/mogsafe/cite.py citations <change dir>   # writes citations.list
   python3 -I tools/mogsafe/cite.py trailer <change dir> --message <draft> > <message>
   ```

   Commit the change with its snapshots and `citations.list`, with `git commit -F <message>`.
   `--message` takes the draft commit message, ending with its Co-Authored-By and
   Claude-Session lines, and prints it with the trailer added to that last paragraph by
   `git interpret-trailers`. Without `--message`, `trailer` prints the trailer line alone.

   The `Mogsafe-Captures:` line must be in the message's last paragraph, together with
   Co-Authored-By and Claude-Session, with no blank line between them:

   ```text
   Mogsafe-Captures: <ids>
   Co-Authored-By: ...
   Claude-Session: ...
   ```

   Git reads only the last paragraph as trailers. A `Mogsafe-Captures:` line followed by a
   blank line is not a trailer: changes-line refuses the commit, the MOGSAFE.md check fails,
   and `tools/lsb-local/lsb-update.sh` does not warn about it. Three published commits have
   that mistake (`citations.NOT_A_GIT_TRAILER`); no other commit is excused.

   Then add the MOGSAFE.md line in a follow-up commit:

   ```sh
   python3 -I tools/mogsafe/cite.py changes-line <change dir> --commit <hash> --what "Mob levels from retail" --write
   ```

   changes-line reads `citations.list` as that commit has it (`git show <commit>:<path>`), not
   from the working tree. It refuses a commit without a `Mogsafe-Captures:` trailer.

   MOGSAFE.md merges by union (`.gitattributes`), which keeps both sides of a conflict. So
   `--write` refuses a MOGSAFE.md that `citations.mogsafe_md_problems` finds damaged: more
   or fewer than one `## Changes` heading, a list line not in the format above, a commit
   listed twice, a date above an older one, a commit that is not in the repository, has no
   `Mogsafe-Captures:` git trailer or has another author date, or a paragraph repeated above
   the list. The tests run the same check on the committed MOGSAFE.md. A union merge can
   also keep two versions of one prose line, or bring back a deleted list line that is still
   well formed; no check can tell those apart from an intended edit, so read the merged file.

## Snapshot format

```
{
  "format": 2,
  "query": "<name>",
  "sql": "<the query's SQL, without the page LIMIT>",
  "sql_sha256": "<of sql>",
  "queried_at": "2026-12-08T09:52:44Z",
  "mogsafe_version": {"captures": 9174, "last_capture_ms": 1796723207925, "latest_release": "30261102_1"},
  "page_size": null,
  "pages": [{"queried_at": ..., "mogsafe_version": <the state this page was read at>, "rows": 5}],
  "complete": true,
  "columns": ["capture_id", ...],
  "rows": [
    ["q15Q868JOZVU", ...],
    ...
  ]
}
```

There is one row per line, so a refreshed snapshot diffs row by row. Values are as Mogsafe
returns them. A named tuple, such as an entry of the gap tables' `evidence`, comes back as an
object.

## Citations

Rows link to captures in these ways, and `citations.py` collects all of them:

- a column, or a tuple field, named `capture_id`, `first_capture` or `capture_ids` (an array);
- a `lens_url` (`https://lens.sruon.dev/c/<id>#packet=<n>`) or a `download_url`
  (`https://mogsafe.sruon.dev/c/<id>`), anywhere in a row.

A column such as `captures` counts captures and holds no ids. For a gap table, select
`arrayDistinct(arrayMap(e -> e.capture_id, evidence)) AS capture_ids`. Mogsafe keeps only the
newest 200 evidence entries per gap row, so these are the ids it gives for that row. For an
aggregate, select `groupUniqArray(capture_id) AS capture_ids`.

Every row of a cited query must carry at least one id. Otherwise `cite.py citations` refuses
the query and says what to select. Set `cite = false` for lookup tables.

The trailer and the MOGSAFE.md line list the ids when there are 20 or fewer. For more, they
give a short form that names the committed file, as MOGSAFE.md's Format section describes:

- the trailer: `<N> captures, listed in <change dir>/citations.list in this commit`;
- the MOGSAFE.md line: `<N> captures, listed in <change dir>/citations.list at <commit>`.

A later refresh overwrites `citations.list`. The commit keeps the copy it cited.

## Python API for generators

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # the repository root, for tools/<x>/gen.py

from tools.mogsafe.snapshot import Change
from tools.mogsafe.mobs_yaml import MobsYaml
from tools.mogsafe.sql_rows import SqlFile
from tools.mogsafe.common import MogsafeError, Raw

change = Change(Path(__file__).parent)
if "--refresh" in sys.argv:
    print(change.refresh_plan(), end="")
    sys.exit(0)
rows = change.load("level_gaps").records()     # list of dicts; refuses a stale snapshot

doc = MobsYaml.from_file("data/zones/bibiki_bay/mobs.yaml")
doc.set(16793619, ["level"], [36, 39])                                # a spawn, by id
doc.set("Coastal_Opo-opo", ["attributes", "spawn", "respawn"], 180)   # a template, by name
doc.get(16793619, ["level"])                                          # "[36, 39]", or None
doc.delete("Apsaras", ["attributes", "spawn", "respawn"])
doc.save()

sql = SqlFile.from_file("sql/despoil_effects.sql")
row = sql.find_one("despoil_effects", itemId=644)
row["effectId"]                                                       # 149
by_pair = sql.index("despoil_effects", "itemId", "effectId")         # {(644, 149): [row], ...}
sql.set(row, "effectId", 146)
sql.insert("despoil_effects", [880, 149], after=row, comment="Bone Chip, Defense Down")
sql.delete(row)
sql.save()
```

### mobs.yaml editor

- A mob given as an int, or as a string of digits, is a spawn id under `spawns:`. Any other
  string is a template name under `templates:`. Pass `section=` to choose one directly.
- Keys missing from the path are created at the end of their parent mapping. A path goes
  through mappings only, not through lists.
- Values are written in the formatter's style: flow lists `[36, 39]`, plain strings where YAML
  allows them, single quotes otherwise. `Raw("<yaml>")` writes a value exactly as given.
- Only the edited lines change, plus the lines of their alignment run. The run is re-aligned
  with `tools/yaml/format.py`'s own `align` function, so a file that passes
  `format.py --check` still passes after an edit. `format.py` cannot be imported without
  `ruamel.yaml`, so its alignment functions are read from that file's source.

### SQL row editor

- It reads one statement per line, ``INSERT INTO `t` VALUES (...);  -- comment``, including the
  `VALUE` and `VALUES(` spellings, an explicit column list, strings with `\'` or `''`, `NULL`,
  `0x` literals, and expressions such as `@FLAG_A | @FLAG_B`.
- Column names come from the file's `CREATE TABLE`.
- A table written as a multi-row INSERT, or with a statement spanning lines (in this tree,
  `cheat_types` and `unity_system`), raises `MultiRowInsertError`.
- Lookups and `row[column]` return Python values: str, int, float, None, or `Raw` for
  `0x` literals and expressions.
- A changed value replaces only its own token. A float keeps the decimals of the literal it
  replaces (`172.250` stays three). A new row copies the `INSERT INTO ... VALUES (` text of the
  row it follows.

## Tests

```sh
python3 -I tools/mogsafe/test_mogsafe.py
```

The tests are offline. They use fixture responses recorded from Mogsafe (`fixtures/`) and the
committed example change. They also round-trip every `data/zones/*/mobs.yaml` and
`sql/*.sql` file in the tree. When `ruamel.yaml` and `pyyaml` are installed, edited mobs.yaml
text also goes through `format.py`'s `format_text`.
