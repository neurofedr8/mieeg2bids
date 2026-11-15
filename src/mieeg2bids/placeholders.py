"""Dataset-level BIDS files with explicit ``TODO`` placeholders.

Files are only created when absent, so edits made by the user are never overwritten. No dates or
times are written (see the timestamp-removal requirements).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from mne_bids import make_dataset_description

from .config import Config

MARKER = "TODO"
README_TEXT = (
    "TODO: describe this dataset: study aims, participants, acquisition, task(s) and any "
    "preprocessing.\n\nConverted to BIDS with mieeg2bids.\n"
)
CHANGES_TEXT = "1.0.0\n  - TODO: describe this release. Initial conversion with mieeg2bids.\n"
# Files the user may have edited; MNE-BIDS rewrites some of them on every write.
PROTECTED_FILES = ("dataset_description.json", "README", "CHANGES")
PLACEHOLDER_FILES = ("dataset_description.json", "README", "CHANGES", "participants.json")


@contextmanager
def preserve_existing(output: Path) -> Iterator[None]:
    """Restore dataset-level files that existed before the run to their exact original bytes."""
    before = {n: (output / n).read_bytes() for n in PROTECTED_FILES if (output / n).exists()}
    try:
        yield
    finally:
        for name, content in before.items():
            path = output / name
            if not path.exists() or path.read_bytes() != content:
                path.write_bytes(content)


def ensure_dataset_files(output: Path, config: Config) -> None:
    """Create ``dataset_description.json``, ``README`` and ``CHANGES`` if they do not exist."""
    info = config.dataset
    description = output / "dataset_description.json"
    if not description.exists():
        make_dataset_description(
            path=output,
            name=info.name or f"{MARKER}: dataset name",
            authors=info.authors or [f"{MARKER}: authors"],
            data_license=info.license or f"{MARKER}: license",
            dataset_type="raw",
            overwrite=True,
        )
        if info.bids_version:
            data = json.loads(description.read_text())
            data["BIDSVersion"] = info.bids_version
            description.write_text(json.dumps(data, indent=4) + "\n")
    for name, text in (("README", README_TEXT), ("CHANGES", CHANGES_TEXT)):
        path = output / name
        if not path.exists():
            path.write_text(text)


def describe_participant_columns(output: Path, columns: list[str]) -> None:
    """Add a ``TODO`` description to ``participants.json`` for columns that lack one."""
    path = output / "participants.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    changed = False
    for column in columns:
        if column not in data:
            data[column] = {"Description": f"{MARKER}: describe this column"}
            changed = True
    if changed or not path.exists():
        path.write_text(json.dumps(data, indent=4) + "\n")


def files_with_placeholders(output: Path) -> list[str]:
    """Dataset-level files that still contain the ``TODO`` marker."""
    found = []
    for name in PLACEHOLDER_FILES:
        path = output / name
        if path.exists() and MARKER in path.read_text(errors="replace"):
            found.append(name)
    return found
