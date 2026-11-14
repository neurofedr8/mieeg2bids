# mieeg2bids

Convert minimally structured raw EEG, MEG and iEEG recordings to a [BIDS](https://bids.neuroimaging.io)
dataset with [MNE-BIDS](https://mne.tools/mne-bids), including Cerca Magnetics OPM-MEG (`.cMEG`).

You describe how source files map to BIDS entities in a YAML file; the tool plans the output,
reports problems before writing anything, and never modifies the source data.

## Install

```bash
uv venv && uv pip install -e ".[dev]"
```

## Usage

```bash
# 1. Preview: prints the planned source -> BIDS paths and problems, writes nothing
mieeg2bids convert SOURCE OUTPUT --config examples/config.yaml --dry-run

# 2. Convert
mieeg2bids convert SOURCE OUTPUT --config examples/config.yaml

# Re-runs skip recordings whose source is unchanged; --overwrite replaces existing outputs
mieeg2bids convert SOURCE OUTPUT --config examples/config.yaml --overwrite

# Run the BIDS validator afterwards (needs a `bids-validator` executable on PATH)
mieeg2bids convert SOURCE OUTPUT --config examples/config.yaml --validate
```

The exit status is non-zero if any recording failed to convert or was ambiguous, invalid or
colliding. Files matching no rule are reported as `unmapped` but do not fail the run.

## Configuration

See [`examples/config.yaml`](examples/config.yaml) for a complete example covering EEG, iEEG,
MEG and Cerca OPM-MEG.

- **`rules`**: each rule has a `pattern` (regular expression applied to the path relative to the
  source directory), a `datatype` (`eeg`, `meg` or `ieeg`) and `entities`. Entity values are
  literals or templates referring to named groups, e.g. `'{subject}'`. `sub` and `task` are
  required; `ses` and `run` are optional (labels must be alphanumeric, `run` digits only).
- **`participants`**: optional attributes written to `participants.tsv`.
- **`event_names`**: optional mapping from annotation names to event codes.
- **`dataset`**: name, authors, license and BIDS version for `dataset_description.json`.
- **`reader` / `reader_options`**: select a specific reader and pass it options.

Before converting, the tool reports files that match no rule (`unmapped`), several rules
(`ambiguous`), produce invalid labels (`invalid`), or map to the same BIDS path (`collision`);
none of those files is written.

## Cerca OPM-MEG

A recording is a `.cMEG` file plus companion files sharing its base name (the file name without
`_meg.cMEG`):

| File | Needed | Provides |
| --- | --- | --- |
| `<name>_meg.cMEG` | yes | channel data (big-endian blocks) |
| `<name>_meg.json` | yes | `SamplingFrequency` |
| `<name>_channels.tsv` | yes | channel names, types, units, optional `V_nT` calibration |
| `<name>_HelmConfig.tsv` | no | sensor positions and orientations |

Output is a FIF file in the BIDS `meg` folder with `Manufacturer: Cerca Magnetics`. The
internal timestamp row is dropped, trigger channels become events, and the coordinate system is
declared as `Other` (the Cerca helmet frame) because it is not registered to the head.

**Status:** the reader follows the layout used by FieldTrip's `cerca_cmeg.m` and has only been
tested on synthetic recordings. The interpretation of `V_nT` (volts per nT, so data are scaled
to tesla) is unconfirmed until a real recording is tested.

## Development

```bash
pytest
ruff check .
```
