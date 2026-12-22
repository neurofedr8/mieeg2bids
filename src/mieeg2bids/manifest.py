"""Per-recording manifest used to skip unchanged sources on re-runs.

Only sizes and content hashes are stored, never timestamps. Entries are keyed by source path,
or by BIDS target for anonymized recordings because source file names can identify people.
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
        entry = self.entries.get(rel) or self.entries.get(target)
        return bool(entry) and entry["fingerprint"] == fp and entry["target"] == target

    def anonymized(self, target: str) -> bool:
        return bool(self.entries.get(target, {}).get("anonymized"))

    def record(self, rel: str, fp: dict, target: str, *, anonymized: bool = False) -> None:
        # drop earlier entries for this recording, so that no source name lingers
        self.entries = {
            k: v for k, v in self.entries.items() if k != rel and v["target"] != target
        }
        entry = {"fingerprint": fp, "target": target}
        if anonymized:
            entry["anonymized"] = True
        self.entries[target if anonymized else rel] = entry

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.entries, indent=2, sort_keys=True) + "\n")
        ignore = self.path.parent.parent / ".bidsignore"
        lines = ignore.read_text().splitlines() if ignore.exists() else []
        if f"{MANIFEST_DIR}/" not in lines:
            ignore.write_text("\n".join([*lines, f"{MANIFEST_DIR}/"]) + "\n")
