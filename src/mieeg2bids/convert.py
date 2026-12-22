"""Write planned recordings to a BIDS dataset with MNE-BIDS."""

from __future__ import annotations

import csv
import re
import shutil
import subprocess
import tempfile
import warnings
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

import mne
import numpy as np
from mne.io.constants import FIFF
from mne_bids import BIDSPath, update_sidecar_json, write_raw_bids

from .config import Config
from .manifest import Manifest, fingerprint
from .placeholders import (
    describe_participant_columns,
    ensure_dataset_files,
    files_with_placeholders,
    preserve_existing,
    readmes,
)
from .planner import PlanItem
from .readers import ReaderError, read_recording


@dataclass
class Outcome:
    source: str
    status: str  # converted|skipped|failed|unmapped|ambiguous|conflict|invalid|collision
    target: str | None = None
    detail: str = ""


@dataclass
class Report:
    outcomes: list[Outcome] = field(default_factory=list)
    validation: str = "not requested"
    placeholders: list[str] = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(o.status == status for o in self.outcomes)

    @property
    def exit_code(self) -> int:
        bad = {"failed", "ambiguous", "conflict", "invalid", "collision"}
        return int(any(o.status in bad for o in self.outcomes))

    def render(self) -> str:
        lines = [f"{o.status:<10} {o.source}" + (f" -> {o.target}" if o.target else "")
                 + (f"  [{o.detail}]" if o.detail else "") for o in self.outcomes]
        summary = ", ".join(
            f"{self.count(s)} {s}" for s in
            ("converted", "skipped", "failed", "unmapped", "ambiguous", "conflict", "invalid", "collision")
            if self.count(s)
        ) or "nothing to do"
        lines.append(f"\nSummary: {summary}")
        lines.append(f"Validation: {self.validation}")
        if self.placeholders:
            lines.append("Placeholders to complete: " + ", ".join(self.placeholders))
        return "\n".join(lines)


def format_plan(items: list[PlanItem]) -> str:
    rows = []
    for item in items:
        target = item.bids_rel or "-"
        messages = item.problems + item.notes
        note = f"  [{'; '.join(messages)}]" if messages else ""
        rows.append(f"{item.status:<10} {item.rel} -> {target}{note}")
    return "\n".join(rows)


def _bids_path(item: PlanItem, root: Path) -> BIDSPath:
    e = item.entities
    return BIDSPath(
        subject=e["sub"], session=e.get("ses"), task=e["task"], run=e.get("run"),
        datatype=item.datatype, root=root,
    )


def _recording_files(bids_path: BIDSPath, datatype: str) -> list[Path]:
    """Data files of exactly this recording, in any format, including split parts.

    Sidecar JSON files are left out: MNE-BIDS rewrites them.
    """
    stem = bids_path.copy().update(suffix=None, extension=None).basename
    name = re.compile(rf"{re.escape(stem)}(_split-\d+)?_({datatype}|markers)(\.(?!json$)\w+)?")
    folder = bids_path.directory
    return sorted(p for p in folder.glob("*") if name.fullmatch(p.name))


def _drop_scans_rows(bids_path: BIDSPath, removed: list[Path]) -> None:
    session = bids_path.directory.parent
    names = {p.relative_to(session).as_posix() for p in removed}
    for scans in session.glob("*_scans.tsv"):
        with scans.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            fields, rows = reader.fieldnames, list(reader)
        kept = [r for r in rows if r["filename"] not in names]
        if len(kept) < len(rows):
            with scans.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=fields, delimiter="\t")
                writer.writeheader()
                writer.writerows(kept)


@contextmanager
def _replacing(bids_path: BIDSPath, datatype: str) -> Iterator[None]:
    """Remove a recording's earlier data files, so that none survives a change of format.

    They are set aside while the new ones are written and put back if writing fails.
    """
    old = _recording_files(bids_path, datatype)
    held = Path(tempfile.mkdtemp(prefix=".held-", dir=bids_path.root))
    try:
        for path in old:
            path.rename(held / path.name)
        yield
    except BaseException:
        for path in old:
            if (held / path.name).exists():
                if path.is_dir():
                    shutil.rmtree(path)
                (held / path.name).replace(path)
        held.rmdir()
        raise
    _drop_scans_rows(bids_path, [p for p in old if not p.exists()])
    shutil.rmtree(held)


def _event_id(raw: mne.io.BaseRaw, config: Config) -> dict[str, int] | None:
    """Configured name-to-code mapping for the annotations present (events come from them)."""
    if len(raw.annotations) == 0 or not config.event_names:
        return None
    present = set(raw.annotations.description)
    return {k: v for k, v in config.event_names.items() if k in present} or None


def _annotate_cerca_sidecar(raw: mne.io.BaseRaw, bids_path: BIDSPath) -> None:
    device = raw.info.get("device_info") or {}
    if device.get("type") != "OPM" or device.get("model") != "Cerca":
        return
    sidecar = bids_path.copy().update(suffix="meg", extension=".json")
    update_sidecar_json(sidecar, {"Manufacturer": "Cerca Magnetics", "SensorType": "OPM"})
    has_geometry = any(
        np.isfinite(ch["loc"][:3]).all() and ch["kind"] == FIFF.FIFFV_MEG_CH
        for ch in raw.info["chs"]
    )
    description = (
        "Cerca OPM helmet (device) frame, RAS orientation, positions from the helmet "
        "configuration; not registered to the head"
        if has_geometry
        else "No sensor geometry available for this recording"
    )
    coordsystem = bids_path.copy().update(
        task=None, run=None, suffix="coordsystem", extension=".json"
    )
    update_sidecar_json(coordsystem, {
        "MEGCoordinateSystem": "Other",
        "MEGCoordinateUnits": "m",
        "MEGCoordinateSystemDescription": description,
    })


def _write_participants_extras(root: Path, config: Config) -> None:
    path = root / "participants.tsv"
    if not config.participants or not path.exists():
        return
    with path.open(newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
        fields = list(rows[0].keys()) if rows else ["participant_id"]
    extra = sorted({k for attrs in config.participants.values() for k in attrs} - set(fields))
    fields += extra
    for row in rows:
        label = row["participant_id"].removeprefix("sub-")
        attrs = config.participants.get(label, {})
        for key in extra:
            row[key] = str(attrs.get(key, "n/a"))
        for key, value in attrs.items():
            if key in row and row[key] in ("n/a", ""):
                row[key] = str(value)
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)
def _convert(
    items: list[PlanItem], config: Config, output: Path, *, overwrite: bool = False,
    daysback: int | None = None,
) -> Report:
    report = Report()
    output.mkdir(parents=True, exist_ok=True)
    manifest = Manifest(output)
    ensure_dataset_files(output, config)

    for item in items:
        if not item.ok:
            report.outcomes.append(Outcome(item.rel, item.status, detail="; ".join(item.problems)))
            continue
        target = item.bids_rel
        try:
            fp = fingerprint(item.source)
            bids_path = _bids_path(item, output)
            exists = bool(bids_path.copy().update(suffix=item.datatype).match())
            if daysback and not overwrite and exists and not manifest.anonymized(target):
                report.outcomes.append(Outcome(
                    item.rel, "conflict", target,
                    "exists and was not anonymized by this tool: use --overwrite",
                ))
                continue
            if not overwrite and manifest.unchanged(item.rel, fp, target):
                report.outcomes.append(Outcome(item.rel, "skipped", target, "already converted"))
                continue
            if not overwrite and exists:
                report.outcomes.append(Outcome(item.rel, "skipped", target, "already exists"))
                continue
            raw = read_recording(item.source, item.reader, item.reader_options)
            if item.retype:
                raw.set_channel_types({
                    name: item.retype
                    for name, kind in zip(raw.ch_names, raw.get_channel_types(), strict=True)
                    if kind == "eeg"
                })
            event_id = _event_id(raw, config)
            kwargs = {}
            if raw.preload:  # in-memory data (e.g. Cerca): MNE-BIDS needs an explicit format
                kwargs = {
                    "allow_preload": True,
                    "format": "FIF" if item.datatype == "meg" else "BrainVision",
                }
            if event_id is not None:
                kwargs["event_id"] = event_id
            notes = list(item.notes)
            if daysback:
                kwargs["anonymize"] = {"daysback": daysback}
                date = raw.info["meas_date"]
                if date is not None and (date - timedelta(days=daysback)).year >= 1925:
                    notes.append("anonymized date is not before 1925: use a larger DAYSBACK")
            replacing = (
                _replacing(bids_path, item.datatype) if daysback and exists else nullcontext()
            )
            with replacing, warnings.catch_warnings():
                warnings.simplefilter("ignore")
                # overwrite=True only lets MNE-BIDS merge into shared files (participants,
                # scans); existing targets were skipped above and existing values restored later.
                write_raw_bids(
                    raw, bids_path, overwrite=True, verbose="error",
                    readme=not readmes(output), **kwargs
                )
            _annotate_cerca_sidecar(raw, bids_path)
            manifest.record(item.rel, fp, target, anonymized=daysback is not None)
            report.outcomes.append(Outcome(item.rel, "converted", target, "; ".join(notes)))
        except ReaderError as exc:
            report.outcomes.append(Outcome(item.rel, "failed", target, str(exc)))
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the others
            report.outcomes.append(Outcome(item.rel, "failed", target, f"{type(exc).__name__}: {exc}"))

    _write_participants_extras(output, config)
    extra_columns = sorted({k for attrs in config.participants.values() for k in attrs})
    if (output / "participants.tsv").exists():
        describe_participant_columns(output, extra_columns)
    manifest.save()
    return report


def convert(
    items: list[PlanItem], config: Config, output: Path, *, overwrite: bool = False,
    daysback: int | None = None,
) -> Report:
    """Convert planned items; dataset-level files edited by the user are never changed."""
    with preserve_existing(output):
        report = _convert(items, config, output, overwrite=overwrite, daysback=daysback)
    report.placeholders = files_with_placeholders(output)
    return report


def run_validator(output: Path) -> str:
    exe = shutil.which("bids-validator")
    if exe is None:
        return "not performed (bids-validator executable not found)"
    proc = subprocess.run([exe, str(output)], check=False, capture_output=True, text=True)
    status = "passed" if proc.returncode == 0 else "reported errors"
    return f"{status}\n{proc.stdout}{proc.stderr}".rstrip()
