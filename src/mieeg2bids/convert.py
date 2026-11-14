"""Write planned recordings to a BIDS dataset with MNE-BIDS."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import mne
import numpy as np
from mne.io.constants import FIFF
from mne_bids import BIDSPath, make_dataset_description, update_sidecar_json, write_raw_bids

from .config import Config
from .manifest import Manifest, fingerprint
from .planner import PlanItem
from .readers import ReaderError, read_recording


@dataclass
class Outcome:
    source: str
    status: str  # converted | skipped | failed | unmapped | ambiguous | invalid | collision
    target: str | None = None
    detail: str = ""


@dataclass
class Report:
    outcomes: list[Outcome] = field(default_factory=list)
    validation: str = "not requested"

    def count(self, status: str) -> int:
        return sum(o.status == status for o in self.outcomes)

    @property
    def exit_code(self) -> int:
        bad = {"failed", "ambiguous", "invalid", "collision"}
        return int(any(o.status in bad for o in self.outcomes))

    def render(self) -> str:
        lines = [f"{o.status:<10} {o.source}" + (f" -> {o.target}" if o.target else "")
                 + (f"  [{o.detail}]" if o.detail else "") for o in self.outcomes]
        summary = ", ".join(
            f"{self.count(s)} {s}" for s in
            ("converted", "skipped", "failed", "unmapped", "ambiguous", "invalid", "collision")
            if self.count(s)
        ) or "nothing to do"
        lines.append(f"\nSummary: {summary}")
        lines.append(f"Validation: {self.validation}")
        return "\n".join(lines)


def format_plan(items: list[PlanItem]) -> str:
    rows = []
    for item in items:
        target = item.bids_rel or "-"
        note = f"  [{'; '.join(item.problems)}]" if item.problems else ""
        rows.append(f"{item.status:<10} {item.rel} -> {target}{note}")
    return "\n".join(rows)


def _bids_path(item: PlanItem, root: Path) -> BIDSPath:
    e = item.entities
    return BIDSPath(
        subject=e["sub"], session=e.get("ses"), task=e["task"], run=e.get("run"),
        datatype=item.datatype, root=root,
    )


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


def convert(
    items: list[PlanItem], config: Config, output: Path, *, overwrite: bool = False
) -> Report:
    report = Report()
    output.mkdir(parents=True, exist_ok=True)
    manifest = Manifest(output)
    description = output / "dataset_description.json"
    if not description.exists():
        info = config.dataset
        make_dataset_description(
            path=output, name=info.name, authors=info.authors or None,
            data_license=info.license, dataset_type="raw", overwrite=True,
        )
        if info.bids_version:
            data = json.loads(description.read_text())
            data["BIDSVersion"] = info.bids_version
            description.write_text(json.dumps(data, indent=4) + "\n")

    for item in items:
        if not item.ok:
            report.outcomes.append(Outcome(item.rel, item.status, detail="; ".join(item.problems)))
            continue
        target = item.bids_rel
        try:
            fp = fingerprint(item.source)
            if not overwrite and manifest.unchanged(item.rel, fp, target):
                report.outcomes.append(Outcome(item.rel, "skipped", target, "already converted"))
                continue
            raw = read_recording(item.source, item.reader, item.reader_options)
            event_id = _event_id(raw, config)
            kwargs = {}
            if raw.preload:  # in-memory data (e.g. Cerca): MNE-BIDS needs an explicit format
                kwargs = {
                    "allow_preload": True,
                    "format": "FIF" if item.datatype == "meg" else "BrainVision",
                }
            if event_id is not None:
                kwargs["event_id"] = event_id
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                write_raw_bids(
                    raw, _bids_path(item, output), overwrite=overwrite, verbose="error", **kwargs
                )
            _annotate_cerca_sidecar(raw, _bids_path(item, output))
            manifest.record(item.rel, fp, target)
            report.outcomes.append(Outcome(item.rel, "converted", target))
        except FileExistsError as exc:
            report.outcomes.append(Outcome(item.rel, "skipped", target, f"exists: {exc}"))
        except ReaderError as exc:
            report.outcomes.append(Outcome(item.rel, "failed", target, str(exc)))
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the others
            report.outcomes.append(Outcome(item.rel, "failed", target, f"{type(exc).__name__}: {exc}"))

    _write_participants_extras(output, config)
    manifest.save()
    return report


def run_validator(output: Path) -> str:
    exe = shutil.which("bids-validator")
    if exe is None:
        return "not performed (bids-validator executable not found)"
    proc = subprocess.run([exe, str(output)], check=False, capture_output=True, text=True)
    status = "passed" if proc.returncode == 0 else "reported errors"
    return f"{status}\n{proc.stdout}{proc.stderr}".rstrip()
