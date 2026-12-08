"""
Citation of the Mogsafe captures the zone weather generator used (see MOGSAFE.md).

The id list is too long for a commit trailer, so the trailer and the MOGSAFE.md line name the
committed file that lists the ids, as MOGSAFE.md's terms allow ("beside what you publish").
"""

from pathlib import Path

from mogsafe_data import CAPTURES_FILE, load_capture_ids

REPO_ROOT = Path(__file__).resolve().parents[2]


def captures_reference() -> str:
    ids = load_capture_ids()
    return f"{len(ids):,} ids in {CAPTURES_FILE.relative_to(REPO_ROOT).as_posix()}"


def trailer() -> str:
    return f"Mogsafe-Captures: {captures_reference()}"


def changes_line(commit: str, date: str, what: str) -> str:
    """One line for MOGSAFE.md's Changes list."""
    return f"{commit} | {date} | {captures_reference()} | {what}"
