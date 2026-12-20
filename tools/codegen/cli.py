import argparse
from pathlib import Path

from .common import ENUMS_DIR, ROOT, TEMPLATES_DIR, ZONES_DIR, write_if_changed
from .enum_codegen import emit_pure_enum, emit_table_enums
from .validate import validate_data_yamls


def enum_inputs_newer_than(stamps: list[Path]) -> bool:
    """True when any stamp is missing or older than an input, so some output may be missing or stale."""
    if not all(stamp.exists() for stamp in stamps):
        return True
    stamp_mtime = min(stamp.stat().st_mtime for stamp in stamps)
    inputs = [
        *Path(__file__).parent.glob("*.py"),
        *TEMPLATES_DIR.glob("*.j2"),
        *(path for path in (ROOT / "data").rglob("*.yaml") if not path.is_relative_to(ZONES_DIR)),
        *ROOT.glob("modules/*/data/*.yaml"),
    ]
    return any(input_path.stat().st_mtime > stamp_mtime for input_path in inputs)


def main():
    """Rendering is skipped while the stamp is newer than every input; `--validate` always runs."""
    parser = argparse.ArgumentParser()
    parser.add_argument("build_dir")
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Also run schema validation.",
    )
    args = parser.parse_args()

    build_root = Path(args.build_dir)
    schemas_dir = ROOT / "data" / "schemas"
    out_dir = build_root / "generated" / "data" / "enums"
    lua_out_dir = ROOT / "scripts" / "enum"
    # One stamp beside each output directory: the headers live in the build tree and the Lua in
    # the source tree, and either can go while the other stays (a fresh checkout against a kept
    # build tree, as a Docker build with a cached build directory has). A stamp only vouches for
    # the outputs next to it. Keep these paths in step with cmake/project/Codegen.cmake.
    stamps = [build_root / "generated" / ".enum_codegen.stamp", lua_out_dir / ".enum_codegen.stamp"]
    if not enum_inputs_newer_than(stamps):
        if args.validate:
            validate_data_yamls(schemas_dir)
        return

    for directory in (out_dir, lua_out_dir):
        directory.mkdir(parents=True, exist_ok=True)

    # Enums: pure (data/enums/*.yaml) + table-derived (meta.enum: inside a data file).
    enums: list[dict] = []
    for enum_path in sorted(ENUMS_DIR.glob("*.yaml")):
        enums.append(emit_pure_enum(enum_path))
    for data_path in sorted((ROOT / "data").rglob("*.yaml")):
        # No enum comes out of per-zone content, and it is hundreds of files to parse.
        if data_path.is_relative_to(ENUMS_DIR) or data_path.is_relative_to(ZONES_DIR):
            continue

        print(f"scanning {data_path.relative_to(ROOT).as_posix()} for embedded enums ...", flush=True)
        enums.extend(emit_table_enums(data_path))

    for enum in enums:
        write_if_changed(out_dir / (enum["name"] + ".h"), enum["header"])
        if enum["lua"]:
            write_if_changed(lua_out_dir / (enum["lua"]["name"] + ".codegen.lua"), enum["lua"]["content"])

    for stamp in stamps:
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.touch()

    if args.validate:
        validate_data_yamls(schemas_dir)


if __name__ == "__main__":
    main()
