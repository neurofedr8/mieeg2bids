## Context

Greenfield repository; no code exists. See proposal.md for motivation and the specs for requirements. MNE-BIDS (`write_raw_bids`) already handles many EEG/MEG/iEEG formats readable by `mne.io.read_raw`, so the work is discovery, mapping, orchestration, and a Cerca OPM reader. Cerca's on-disk format is not verified here and must be checked against a real sample before the reader is built.

## Goals / Non-Goals

**Goals:**
- Config-driven, scriptable conversion with a clear library API behind a thin CLI.
- Pluggable readers so new vendor formats (Cerca first) can be added without touching orchestration.
- Deterministic, idempotent, non-destructive outputs.

**Non-Goals:**
- GUI, or conversion of MRI/behavioural data.
- Preprocessing or data modification beyond format conversion.
- Reverse conversion (BIDS to raw).

## Decisions

- **Python package `mieeg2bids` with `src/` layout, `pyproject.toml`, CLI via `typer`/`argparse`.** Alternative: notebooks/scripts; rejected for reproducibility. CLI library is a minor choice (argparse avoids a dependency).
- **YAML mapping config validated with `pydantic`.** Rules have `pattern` (regex with named groups or glob), entity values (literal or `{group}` templates), `datatype`, optional `reader`. Alternative: filename convention only; too rigid for "minimally structured" data.
- **Pipeline stages: discover → map → plan → convert → report.** The plan stage produces a list of (source, BIDSPath) records, which powers dry-run, ambiguity and collision checks before any write.
- **Reader registry.** Map file extension/marker to a function returning `mne.io.Raw`; default delegates to `mne.io.read_raw`. Cerca reader registered here. Alternative: special-casing in the converter; rejected as it does not scale.
- **Cerca reader parses the `.cMEG` binary directly, then builds `mne.io.RawArray`.** The documented layout (from the FieldTrip `cerca_cmeg.m` reader) is big-endian: each block starts with an 8-byte header giving rows (channels incl. a timestamp row) and columns (samples per block), the same 8 bytes repeated as a magic number per block, then float64 values stored channel by channel. Companion files supply sampling rate (`_meg.json`), channel names/types/units and `V_nT` calibration (`_channels.tsv`), and sensor positions/orientations (`_HelmConfig.tsv`, RAS, metres, unoccupied slots dropped). Trigger-typed channels become annotations; the timestamp row is dropped. Channels set to `mag`, then written via `write_raw_bids` with `format="FIF"`. The experimental OPyM package (`read_raw_cerca`) and FieldTrip serve as cross-checks, not dependencies. Manufacturer/sensor info goes into the sidecar via MNE-BIDS fields where supported and post-edit of the JSON otherwise.
- **Idempotency via a per-recording manifest** (source path, size, mtime/hash, target path) stored in the output dataset's `.mieeg2bids/` directory (excluded from BIDS via `.bidsignore`). Alternative: rely on MNE-BIDS `overwrite=False` errors only; too coarse for reporting.
- **Validation by invoking the `bids-validator` executable if present**, else report "not performed".
- **Testing:** pytest with small synthetic fixtures (generated via MNE) for EEG/MEG/iEEG, a synthetic Cerca-like file for unit tests, and a real-sample test marked/skipped when the sample is absent.

## Risks / Trade-offs

- [Cerca format varies by software version, or differs from the third-party reader this layout was taken from] → validate against real samples; keep the reader behind an interface; check block headers and magic numbers on read.
- [`V_nT` calibration unit is ambiguous in the reference reader] → confirm against a real recording and a known-amplitude signal before trusting tesla units.
- [Timestamp row, `_SessionInfo.txt` or `_meg.json` may carry acquisition dates] → exclude them from output and rely on the timestamp-removal audit; see `strip-timestamps-from-output`.
- [OPM sensor geometry/coordinate frame missing or in sensor-array frame] → allow a layout file; warn rather than fail; record frame explicitly.
- [MNE-BIDS has limited OPM-specific sidecar support] → post-process JSON sidecars, confirm validator passes.
- [Regex mappings are error-prone for users] → dry-run, collision and unmapped reporting.
- [Hashing large files is slow] → use size+mtime by default, hash optional.

## Open Questions

- Which Cerca software version will users supply? The block layout is documented, but the encoding of the timestamp row and the contents of `_SessionInfo.txt` and `_meg.json` still need confirming with a real sample during the first Cerca task.
