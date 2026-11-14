"""Per-recording manifest used to skip unchanged sources on re-runs.

Only sizes and content hashes are stored, never timestamps.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

MANIFEST_DIR = ".mieeg2bids"
MANIFEST_FILE = "manifest.json"


def fingerprint(path: Path) -> dict[str, str | int]:
    """Size and SHA-256 of a file, or of all files of a directory (e.g. ``*.ds``)."""
    digest = hashlib.sha256()
    size = 0
    files = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
    for file in files:
        if path.is_dir():
            digest.update(file.relative_to(path).as_posix().encode())
        with file.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                size += len(chunk)
                digest.update(chunk)
    return {"size": size, "sha256": digest.hexdigest()}


class Manifest:
    def __init__(self, root: Path):
        self.path = root / MANIFEST_DIR / MANIFEST_FILE
        self.entries: dict[str, dict] = {}
        if self.path.exists():
            self.entries = json.loads(self.path.read_text())

    def unchanged(self, rel: str, fp: dict, target: str) -> bool:
        entry = self.entries.get(rel)
        return bool(entry) and entry["fingerprint"] == fp and entry["target"] == target

    def record(self, rel: str, fp: dict, target: str) -> None:
        self.entries[rel] = {"fingerprint": fp, "target": target}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.entries, indent=2, sort_keys=True) + "\n")
        ignore = self.path.parent.parent / ".bidsignore"
        lines = ignore.read_text().splitlines() if ignore.exists() else []
        if f"{MANIFEST_DIR}/" not in lines:
            ignore.write_text("\n".join([*lines, f"{MANIFEST_DIR}/"]) + "\n")
