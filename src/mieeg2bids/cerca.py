"""Reader for Cerca Magnetics OPM-MEG recordings (``.cMEG``).

The binary layout and companion files follow the FieldTrip ``cerca_cmeg.m`` reader. They have
NOT yet been verified against a real recording (see the change's task 4.1); in particular the
unit of the ``V_nT`` calibration column is an interpretation (volts per nanotesla).

``.cMEG`` layout (big-endian): a sequence of blocks. Each block starts with an 8-byte header
holding ``rows`` (channels, including a leading timestamp row) and ``cols`` (samples per block)
as uint32, identical in every block, followed by ``rows * cols`` float64 values stored channel
by channel. A trailing incomplete block is ignored.

Companion files share the base name (the file stem without a trailing ``_meg``):
``_meg.json`` (SamplingFrequency) and ``_channels.tsv`` (name, type, units, optional V_nT)
are required; ``_HelmConfig.tsv`` (sensor positions/orientations) is optional.
"""

from __future__ import annotations

import csv
import json
import math
import warnings
from pathlib import Path

import mne
import numpy as np
from mne.io.constants import FIFF

from .readers import ReaderError

NT_TO_T = 1e-9


def _base(path: Path) -> Path:
    stem = path.stem
    if stem.lower().endswith("_meg"):
        stem = stem[:-4]
    return path.with_name(stem)


def _companion(path: Path, suffix: str) -> Path:
    base = _base(path)
    return base.with_name(base.name + suffix)


def read_cmeg_blocks(path: Path) -> np.ndarray:
    """Return the ``(rows, samples)`` float64 array stored in a ``.cMEG`` file."""
    raw = path.read_bytes()
    if len(raw) < 8:
        raise ReaderError(f"{path.name}: file too short for a block header")
    header = raw[:8]
    rows = int.from_bytes(header[:4], "big")
    cols = int.from_bytes(header[4:], "big")
    if rows < 2 or cols < 1:
        raise ReaderError(f"{path.name}: implausible block header (rows={rows}, cols={cols})")
    block_bytes = 8 * (1 + rows * cols)
    n_blocks = len(raw) // block_bytes
    if n_blocks < 1:
        raise ReaderError(f"{path.name}: smaller than one block of {rows}x{cols}")
    blocks = []
    for k in range(n_blocks):
        start = k * block_bytes
        if raw[start:start + 8] != header:
            raise ReaderError(f"{path.name}: magic number mismatch in block {k}")
        payload = np.frombuffer(raw, dtype=">f8", count=rows * cols, offset=start + 8)
        blocks.append(payload.reshape(rows, cols))
    return np.concatenate(blocks, axis=1).astype(np.float64)


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise ReaderError(f"{path.name}: cannot read: {exc}") from exc


def _require(path: Path) -> Path:
    if not path.exists():
        raise ReaderError(f"required companion file missing: {path.name}")
    return path


def _clean_name(name: str) -> str:
    name = name.replace(" ", "").replace("[", "").replace("]", "")
    if name.startswith(("Trigger", "BNC")) and name.endswith("Z"):
        name = name[:-1]
    return name


def _read_channels(path: Path) -> list[dict]:
    with path.open(newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    if not rows or "name" not in rows[0]:
        raise ReaderError(f"{path.name}: must be a TSV with a 'name' column")
    channels = []
    for row in rows:
        v = row.get("V_nT", "n/a")
        try:
            vnt = float(v)
            vnt = None if math.isnan(vnt) else vnt
        except (TypeError, ValueError):
            vnt = None
        channels.append({
            "name": _clean_name(row["name"]),
            "type": (row.get("type") or "").strip(),
            "units": (row.get("units") or "").strip(),
            "vnt": vnt,
        })
    return channels


def read_helm_config(path: Path) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Parse a HelmConfig TSV into ``{channel: (position_m, orientation)}``.

    Columns by index: 0 slot, 1-3 position, 4-6 orientation, 7-8 xy, 9 channel label. The last
    line is dropped (as in the reference reader) and unoccupied slots (``none``) are skipped.
    """
    lines = [ln for ln in path.read_text().splitlines()]
    rows = [ln.split("\t") for ln in lines[:-1]] if len(lines) > 1 else []
    out: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for fields in rows:
        if len(fields) < 10:
            continue
        label = _clean_name(fields[9])
        if label.lower() == "none" or not label:
            continue
        try:
            pos = np.array([float(x) for x in fields[1:4]])
            ori = np.array([float(x) for x in fields[4:7]])
        except ValueError:
            continue  # header or malformed row
        out[label] = (pos, ori)
    return out


def _rotation_with_z(ori: np.ndarray) -> np.ndarray:
    z = ori / np.linalg.norm(ori)
    helper = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
    x = np.cross(helper, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.column_stack([x, y, z])


def _trigger_annotations(data: np.ndarray, names: list[str], types: list[str], sfreq: float):
    onsets, descs = [], []
    for row, (name, typ) in enumerate(zip(names, types, strict=True)):
        if typ.upper() != "TRIG":
            continue
        sig = data[row]
        if sig.max() == sig.min():
            continue
        high = sig > 0.5 * (sig.max() + sig.min())
        edges = np.flatnonzero(high[1:] & ~high[:-1]) + 1
        onsets.extend((edges / sfreq).tolist())
        descs.extend([name] * len(edges))
    return mne.Annotations(onsets, [0.0] * len(onsets), descs)


def read_cerca(path: Path, layout: str | Path | None = None) -> mne.io.BaseRaw:
    """Read a Cerca ``.cMEG`` recording and its companion files into an ``mne.io.Raw``."""
    path = Path(path)
    meg_json = _read_json(_require(_companion(path, "_meg.json")))
    channels = _read_channels(_require(_companion(path, "_channels.tsv")))
    try:
        sfreq = float(meg_json["SamplingFrequency"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ReaderError("_meg.json: missing or invalid SamplingFrequency") from exc

    data = read_cmeg_blocks(path)
    if data.shape[0] - 1 != len(channels):
        raise ReaderError(
            f"{path.name} has {data.shape[0] - 1} channels (excluding the timestamp row) but "
            f"_channels.tsv lists {len(channels)}"
        )
    data = data[1:]  # drop the internal timestamp row

    names = [c["name"] for c in channels]
    types = [c["type"] for c in channels]
    has_calibration = any(c["vnt"] is not None for c in channels)
    if not has_calibration:
        warnings.warn(
            "no V_nT calibration in _channels.tsv: data left uncalibrated as 'misc' channels "
            f"(original units: {sorted({c['units'] for c in channels})})",
            stacklevel=2,
        )
    ch_types, units = [], {}
    for i, c in enumerate(channels):
        if c["vnt"] is not None:
            data[i] = data[i] / c["vnt"] * NT_TO_T  # volts / (volts per nT) -> nT -> T
            ch_types.append("mag")
        elif c["type"].upper() == "TRIG":
            ch_types.append("stim")
        else:
            ch_types.append("misc")
        units[c["name"]] = c["units"]

    info = mne.create_info(names, sfreq, ch_types)
    info["device_info"] = {"type": "OPM", "model": "Cerca"}
    raw = mne.io.RawArray(data, info, verbose="error")
    raw.set_meas_date(None)

    annotations = _trigger_annotations(data, names, types, sfreq)
    if len(annotations):
        raw.set_annotations(annotations)

    layout_path = Path(layout) if layout else _companion(path, "_HelmConfig.tsv")
    if layout_path.exists():
        _apply_geometry(raw, read_helm_config(layout_path))
    else:
        warnings.warn(
            f"no sensor geometry ({layout_path.name} not found): positions omitted", stacklevel=2
        )
    return raw


def _apply_geometry(raw: mne.io.BaseRaw, helm: dict) -> None:
    matched = 0
    for ch in raw.info["chs"]:
        if ch["ch_name"] in helm and ch["kind"] == FIFF.FIFFV_MEG_CH:
            pos, ori = helm[ch["ch_name"]]
            loc = np.zeros(12)
            loc[:3] = pos
            loc[3:] = _rotation_with_z(ori).ravel()
            ch["loc"] = loc
            ch["coil_type"] = FIFF.FIFFV_COIL_QUSPIN_ZFOPM_MAG
            ch["coord_frame"] = FIFF.FIFFV_COORD_DEVICE
            matched += 1
    has_meg = any(ch["kind"] == FIFF.FIFFV_MEG_CH for ch in raw.info["chs"])
    if has_meg and matched == 0:
        warnings.warn("sensor layout matched none of the recording's channels", stacklevel=2)
