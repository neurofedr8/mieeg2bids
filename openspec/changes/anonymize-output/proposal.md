## Why

Raw EEG/MEG/iEEG headers carry acquisition dates and subject and experimenter information that can identify people. Datasets meant for sharing need these anonymized, and MNE-BIDS, which the converter writes with, already provides an established way to do it.

## What Changes

- An opt-in `--anonymize DAYSBACK` option applies MNE-BIDS anonymization: recording dates are shifted `DAYSBACK` days into the past and header information about the subject and experimenter is removed.
- Without the option, dates and header information are kept.
- A shifted date that is not before 1925 is reported.
- The conversion manifest stores no source file names for anonymized recordings.
- A recording already in the output that was not anonymized by this tool is reported as `conflict` unless `--overwrite` is given, which replaces it without leaving identified data files or dates behind.
- This replaces the earlier plan to remove all dates, keep outputs byte-identical, fix archive timestamps and audit the output.

## Capabilities

### New Capabilities
- `anonymization`: Opt-in anonymization of converted recordings, following MNE-BIDS.

### Modified Capabilities
<!-- None in openspec/specs. -->

## Impact

- Code: the CLI, the convert stage and the manifest.
- Dependencies: none beyond MNE/MNE-BIDS.
- Behavior: relative event timing is preserved. `DAYSBACK` reveals the real dates, so users keep it private.
- Depends on `mieeg-to-bids-converter`.
