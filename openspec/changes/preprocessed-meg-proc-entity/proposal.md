## Why

MEG recordings often exist both as raw files and as manufacturer-processed files (MaxFilter SSS/tSSS, movement compensation, head-position outputs, averages), and sometimes only the processed version is exported. Existing tools (e.g. `ln2t/meg2bids`) classify these by filename only and write them to a separate `derivatives/` tree by copying files, duplicating the dataset layout. BIDS allows processed MEG files next to raw ones, identified by a `proc-` entity, so one dataset can hold both with no duplication.

## What Changes

- Detect whether a source MEG file is preprocessed, and with which steps, from the FIF `proc_history` by default; a command-line option switches to filename-suffix detection.
- Assign every preprocessed file a `proc-<steps>` entity; successive steps are joined with `+` (e.g. `proc-tsss+mc`).
- Write raw and preprocessed files of the same recording side by side in the same `meg/` folder of the BIDS dataset, not in `derivatives/`.
- Convert preprocessed files even when no raw partner exists.
- Pair preprocessed files with their raw partner (when present) to keep entities consistent, and handle FIF split files (`-1`, `-2`) as one recording.
- Report conflicts between header and suffix evidence, and files that cannot be written as raw-type data.

## Capabilities

### New Capabilities
- `preprocessed-meg-proc-entity`: Detection of preprocessing steps, `proc-` labelling with `+` joining, side-by-side placement with raw data, partner pairing, and split-file handling.

### Modified Capabilities
<!-- None in openspec/specs; extends the unarchived `bids-conversion` capability of `mieeg-to-bids-converter`. -->

## Impact

- Code: classification and planning stages of the planned `mieeg2bids` package, a new CLI option for the detection mode, BIDS path construction.
- No new dependencies beyond MNE/MNE-BIDS.
- Depends on `mieeg-to-bids-converter` (planning, writer, collision checks) and `regex-entity-config` (entity extraction); filenames suffixes such as `_tsss` must be removed before entity extraction.
- Adds the optional `proc` entity to the plan's collision and report logic.
