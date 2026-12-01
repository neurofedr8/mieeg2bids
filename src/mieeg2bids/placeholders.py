"""Dataset-level BIDS files with explicit ``TODO`` placeholders.

Files are only created when absent, so edits made by the user are never overwritten. No dates or
times are written (see the timestamp-removal requirements).
"""

from __future__ import annotations

import csv
import json
import warnings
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
README_SUFFIXES = ("", ".md", ".rst", ".txt")  # same rule as MNE-BIDS
# Files the user may have edited; MNE-BIDS rewrites some of them on every write.
EDITABLE_FILES = ("dataset_description.json", "CHANGES")


def readmes(output: Path) -> list[Path]:
    """Existing README files, whatever their extension."""
    return sorted(p for p in output.glob("README*") if p.suffix in README_SUFFIXES)


def _read_tsv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def _restore_participants(output: Path, rows_before: list[dict], json_before: dict) -> None:
    """Existing participant values (e.g. from an MRI converter) win over what this run wrote."""
    path = output / "participants.tsv"
    rows = _read_tsv(path)
    if rows_before and rows:
        old = {r["participant_id"]: r for r in rows_before}
        for row in rows:
            row.update({k: v for k, v in old.get(row["participant_id"], {}).items()
                        if v not in ("n/a", "")})
        fields = list(dict.fromkeys([*rows_before[0], *rows[0]]))
        with path.open("w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields, delimiter="\t", restval="n/a")
            writer.writeheader()
            writer.writerows(rows)
    path = output / "participants.json"
    if json_before and path.exists():
        path.write_text(json.dumps({**json.loads(path.read_text()), **json_before}, indent=4) + "\n")


def _existing(output: Path, names: tuple[str, ...]) -> list[Path]:
    return [p for p in (*(output / n for n in names), *readmes(output)) if p.exists()]


@contextmanager
def preserve_existing(output: Path) -> Iterator[None]:
    """Restore dataset-level files that existed before the run to their exact original bytes.

    The participants files are merged instead: existing values are kept, new subjects added.

    MNE-BIDS refuses to run with several READMEs, so extra ones are set aside meanwhile.
    """
    extra = readmes(output)[1:]
    if extra:
        warnings.warn(f"Several README files; using {readmes(output)[0].name}, ignoring "
                      f"{', '.join(p.name for p in extra)}", stacklevel=2)
    held = {p.rename(p.with_name("." + p.name + ".held")): p for p in extra}
    before = {p: p.read_bytes() for p in _existing(output, EDITABLE_FILES)}
    rows_before = _read_tsv(output / "participants.tsv")
    json_path = output / "participants.json"
    json_before = json.loads(json_path.read_text()) if json_path.exists() else {}
    try:
        yield
    finally:
        _restore_participants(output, rows_before, json_before)
        for tmp, orig in held.items():
            tmp.rename(orig)
        for path, content in before.items():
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
        if not (readmes(output) if name == "README" else (output / name).exists()):
            (output / name).write_text(text)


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
    for path in _existing(output, (*EDITABLE_FILES, "participants.json")):
        if MARKER in path.read_text(errors="replace"):
            found.append(path.name)
    return found
