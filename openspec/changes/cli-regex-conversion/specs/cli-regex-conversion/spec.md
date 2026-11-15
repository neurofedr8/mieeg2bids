## Purpose

Let users convert a source directory from the command line with a single regular expression, without writing a configuration file, while keeping the file available for advanced options.

## ADDED Requirements

### Requirement: Regex argument selects and maps files
The system SHALL accept a `--regex` argument whose regular expression is searched in each recording's path relative to the source directory; recordings that match SHALL be converted, with the named groups `subject` and `task` (required) and `session` and `run` (optional) providing their entities and the BIDS output path built from the resulting entities.

#### Scenario: Conversion without a configuration file
- **WHEN** the user runs a conversion with `--regex '^S(?P<subject>\d+)_(?P<task>[a-z]+)_raw\.fif$'` and no configuration file
- **THEN** `S01_rest_raw.fif` is converted to a path using subject `01` and task `rest`

#### Scenario: Regex validated before conversion
- **WHEN** the regex does not compile, uses an unknown group, or lacks the `subject` or `task` group
- **THEN** the system exits before converting anything with an error that names the problem

#### Scenario: Files not matching the regex
- **WHEN** a recording does not match the regex
- **THEN** it is reported as unmapped and not converted

### Requirement: Header entities combine with the regex
When a recording's header provides entity values, the system SHALL apply the same precedence and conflict rules as for configured rules: header values are used, the regex fills the rest, and a disagreement is reported and the file is not converted.

#### Scenario: Header and regex disagree
- **WHEN** the header gives subject `01` and the regex captures subject `02`
- **THEN** the file is reported as conflicting and not converted

### Requirement: Configuration file is optional
The system SHALL NOT require a configuration file. When one is given together with `--regex`, the regex SHALL replace the configuration's rules while the configuration's participants, event names and dataset metadata still apply. When neither is given, the system SHALL extract entities from `key-label` filename tokens for every recording.

#### Scenario: Neither regex nor configuration
- **WHEN** the user converts `sub-01_ses-02_task-rest_run-3_raw.fif` with neither option
- **THEN** the entities are subject `01`, session `02`, task `rest`, run `3`

#### Scenario: Regex with configuration
- **WHEN** both `--regex` and a configuration with participant attributes are given
- **THEN** files are selected by the regex and the attributes appear in `participants.tsv`

### Requirement: Datatype inferred from the recording
When the datatype is not specified, the system SHALL infer it from the recording's channel types: any MEG channel gives `meg`; otherwise any `seeg`, `ecog` or `dbs` channel gives `ieeg`; otherwise any `eeg` channel gives `eeg`. A recording whose datatype cannot be determined, or that has both MEG and intracranial channels, SHALL be reported as invalid with a message naming the `--datatype` option, and MUST NOT be converted.

#### Scenario: MEG with additional EEG channels
- **WHEN** a recording has magnetometer and EEG channels
- **THEN** its datatype is `meg`

#### Scenario: Intracranial recording
- **WHEN** a recording has only `seeg` channels
- **THEN** its datatype is `ieeg`

#### Scenario: Ambiguous recording
- **WHEN** a recording has both MEG and `seeg` channels and no datatype is given
- **THEN** it is reported as invalid, with a hint to use `--datatype`, and is not converted

#### Scenario: Dry run shows the inferred datatype
- **WHEN** the user runs a dry run without specifying a datatype
- **THEN** the planned BIDS path contains the inferred datatype folder and suffix

### Requirement: Datatype override
The system SHALL accept a `--datatype` argument (`eeg`, `meg` or `ieeg`) that overrides inference for all converted recordings, and SHALL report as invalid a recording whose channels cannot be stored under that datatype. A recording that contains MEG channels SHALL always be planned and stored as `meg`, with the plan stating this when `eeg` or `ieeg` was requested.

#### Scenario: Unsupported datatype value
- **WHEN** `--datatype` is given a value other than `eeg`, `meg` or `ieeg`
- **THEN** the system exits with an error listing the valid values

#### Scenario: MEG requested without MEG channels
- **WHEN** `--datatype meg` is given for a recording without MEG channels
- **THEN** that recording is reported as invalid and not converted, and other recordings are unaffected

#### Scenario: EEG requested for a recording with MEG channels
- **WHEN** `--datatype eeg` is given for a recording that also has MEG channels
- **THEN** the planned path uses `meg` and the plan notes that it is stored as `meg`

### Requirement: Intracranial recordings typed as EEG
The system SHALL accept an `--ieeg-type` argument (`seeg`, `ecog` or `dbs`), valid only together with `--datatype ieeg`, that gives the channels typed `eeg` that intracranial type for the conversion. Without it, `--datatype ieeg` on a recording whose channels are typed `eeg` SHALL be reported as invalid with a message naming `--ieeg-type`.

#### Scenario: Retyped channels
- **WHEN** `--datatype ieeg --ieeg-type ecog` is given for a recording whose channels are typed `eeg`
- **THEN** the recording is converted as `ieeg` with its channels recorded as ECoG, and the plan and report say the channels were retyped

#### Scenario: Missing intracranial type
- **WHEN** `--datatype ieeg` is given for a recording whose channels are typed `eeg` and `--ieeg-type` is absent
- **THEN** the recording is reported as invalid with a hint to add `--ieeg-type`, and is not converted

#### Scenario: Option without datatype
- **WHEN** `--ieeg-type` is given without `--datatype ieeg`
- **THEN** the system exits with an error before converting anything

### Requirement: No dataset-metadata arguments
The system MUST NOT require dataset metadata (name, authors, license) on the command line; such values come from the configuration file when present and otherwise from placeholders.

#### Scenario: Minimal invocation
- **WHEN** the user passes only source, output and `--regex`
- **THEN** the conversion completes and dataset files carry placeholder metadata
