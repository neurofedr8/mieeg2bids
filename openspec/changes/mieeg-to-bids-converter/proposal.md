## Why

Research EEG/MEG/iEEG recordings usually arrive as raw vendor files with minimal, ad-hoc folder structure and no BIDS metadata. Converting them by hand, or with one-off scripts, is slow and error-prone and gives inconsistent datasets. OPM-MEG (notably Cerca Magnetics systems) has no native reader in MNE-Python, so these recordings cannot be placed in BIDS at all today.

## What Changes

- New Python package and CLI (`mieeg2bids`) that takes a source directory of raw EEG/MEG/iEEG files plus a user-supplied mapping configuration and writes a valid BIDS dataset using MNE-BIDS.
- Discovery of recordings in minimally structured source trees, with subject/session/task/run entities extracted via configurable patterns, not hard-coded layouts.
- Loader for Cerca OPM-MEG recordings that yields an `mne.io.Raw` object, so the data is written to BIDS as `.fif` with MEG sidecars and channel/position metadata.
- Dry-run, validation and reporting: preview the planned BIDS paths, run the BIDS validator on the output, and emit a conversion log.
- Idempotent re-runs: unchanged recordings are skipped, and nothing is overwritten unless requested.

No breaking changes (greenfield repository).

## Capabilities

### New Capabilities
- `bids-conversion`: Converting discovered raw EEG/MEG/iEEG recordings into a BIDS dataset via MNE-BIDS, including dry-run, validation, reporting and re-run behavior.
- `conversion-mapping`: User-provided configuration that maps source files to BIDS entities, datatype, and dataset-level metadata.
- `cerca-opm-import`: Reading Cerca OPM-MEG raw data into MNE objects and exporting it as FIF in BIDS, with sensor and channel metadata.

### Modified Capabilities
<!-- none: no existing specs -->

## Impact

- New code: Python package, CLI entry point, tests, sample fixtures (repository is currently empty apart from OpenSpec scaffolding).
- Dependencies: `mne`, `mne-bids`, `pyyaml`, a CLI library, and optionally the BIDS validator; the Cerca reader may be a new in-repo module or an external package (see design).
- Needs a representative Cerca OPM sample recording for tests; its on-disk format must be confirmed against real data.
