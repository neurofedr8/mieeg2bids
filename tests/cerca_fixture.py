"""Synthetic Cerca-style recording written from the documented ``.cMEG`` layout."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

SFREQ = 100.0
N_OPM = 3
COLS = 50
N_SAMPLES = 500
VNT = 2.0  # volts per nT (interpretation)
DATE = "2023-07-14"


def signal_nt() -> np.ndarray:
    rng = np.random.default_rng(1)
    return rng.standard_normal((N_OPM, N_SAMPLES)) * 10.0  # nT


def write_cerca(
    folder: Path, name: str = "rec", *, helm=True, sessioninfo=True, channels=True, meg_json=True,
    vnt=True, corrupt_magic=False,
) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    nt = signal_nt()
    trig = np.zeros((1, N_SAMPLES))
    trig[0, 100:110] = 5.0
    trig[0, 300:310] = 5.0
    stamp = (1.7e9 + np.arange(N_SAMPLES) / SFREQ)[None, :]
    data = np.vstack([stamp, nt * VNT, trig])
    rows = data.shape[0]
    header = rows.to_bytes(4, "big") + COLS.to_bytes(4, "big")
    chunks = []
    for k in range(N_SAMPLES // COLS):
        block_header = bytearray(header)
        if corrupt_magic and k == 3:
            block_header[7] ^= 0xFF
        block = data[:, k * COLS:(k + 1) * COLS]
        chunks.append(bytes(block_header) + block.astype(">f8").tobytes())
    base = folder / name
    cmeg = folder / f"{name}_meg.cMEG"
    cmeg.write_bytes(b"".join(chunks))
    if meg_json:
        (folder / f"{name}_meg.json").write_text(
            json.dumps({"SamplingFrequency": SFREQ, "RecordingDate": DATE})
        )
    if channels:
        header_line = "name\ttype\tunits" + ("\tV_nT" if vnt else "")
        lines = [header_line]
        for i in range(N_OPM):
            lines.append(f"A{i+1} [X]\tMEG\tV" + (f"\t{VNT}" if vnt else ""))
        lines.append("TriggerZ\tTRIG\tV" + ("\tn/a" if vnt else ""))
        (folder / f"{name}_channels.tsv").write_text("\n".join(lines) + "\n")
    if sessioninfo:
        (folder / f"{name}_SessionInfo.txt").write_text(f"Session recorded {DATE} 10:11:12\n")
    if helm:
        rows_ = ["slot\tx\ty\tz\tnx\tny\tnz\tu\tv\tchannel"]
        for i in range(N_OPM):
            rows_.append(f"S{i}\t{0.01*i}\t0.02\t0.09\t0\t0\t1\t0\t0\tA{i+1}[X]")
        rows_.append("S9\t0\t0\t0\t0\t0\t1\t0\t0\tnone")
        rows_.append("")  # last line dropped by the reader
        (folder / f"{name}_HelmConfig.tsv").write_text("\n".join(rows_))
    del base
    return cmeg
