## Why

Converting a folder today needs a YAML configuration file even for the simplest case, and dataset-level files (`dataset_description.json`, README, `participants.tsv`) only exist if the user fills in a config. For quick, scriptable conversions the natural interface is a command line: one regex that says which files to convert and how their path maps to subject, task, session and run, with everything else derived from the data or filled with clearly marked placeholders, as heudiconv does for DICOMs.

## What Changes

- `mieeg2bids convert SOURCE OUTPUT` works with a single `--regex` argument: the regex selects the files to convert and its named groups (`subject`, `task`, optionally `session`, `run`) give the entities, combined with header entities when readers expose them. The output path is built from the resulting entities.
- `--config` becomes optional. It remains for what does not fit on a command line (participants attributes, event-name mappings, several rules, reader options, dataset metadata). `--regex` replaces the config's rules; the other config sections still apply.
- With neither `--regex` nor `--config`, the key-label default (`sub-01_task-rest_run-2`) applies to every recording in the source.
- The datatype (`eeg`, `meg`, `ieeg`) is inferred from the recording's channel types when not given; an optional `--datatype` overrides it, and `--ieeg-type seeg|ecog|dbs` says what channels typed `eeg` really are for intracranial recordings. Ambiguous or undeterminable recordings are reported, not guessed.
- The tool writes the dataset-level files that BIDS requires or recommends with clearly marked `TODO` placeholders when no real values were supplied (`dataset_description.json`, `README`, `CHANGES`, `participants.tsv`, `participants.json`), never overwrites a file the user has edited, and lists the placeholders to complete in the conversion report.
- No flags for dataset metadata (name, authors, license); the config file (or editing the placeholders) is the way to set them.

## Capabilities

### New Capabilities
- `cli-regex-conversion`: Command-line conversion driven by one regex, optional config, and datatype inference with an optional override.
- `dataset-placeholders`: Generation of dataset-level BIDS files with explicit placeholders, preserved on re-runs, and reported to the user.

### Modified Capabilities
<!-- None in openspec/specs; extends the unarchived `bids-conversion` and `conversion-mapping` capabilities of `mieeg-to-bids-converter`. -->

## Impact

- Code: CLI argument handling, building an in-memory configuration from flags, a datatype inference step in the plan stage (opens recording headers during planning), and a new placeholder writer called after conversion.
- No new runtime dependencies.
- Depends on `mieeg-to-bids-converter` and `regex-entity-config` (both implemented).
- Behavior change: `--config` is no longer required, and datasets get placeholder files by default.
