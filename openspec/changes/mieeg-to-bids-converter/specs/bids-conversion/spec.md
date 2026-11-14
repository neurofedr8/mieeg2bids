## Purpose

Convert minimally structured raw EEG, MEG and iEEG recordings into a BIDS-compliant dataset, safely and reproducibly.

## ADDED Requirements

### Requirement: Convert supported recordings to BIDS
The system SHALL convert each mapped recording in a source directory into a BIDS dataset in the output directory, for EEG, MEG and iEEG datatypes, with the correct datatype folder, filename entities, sidecar JSON, channels and events files, and dataset-level files.

#### Scenario: EEG recording converted
- **WHEN** the user converts a source directory containing a raw EEG file that the mapping assigns to subject `01`, task `rest`
- **THEN** the output contains `sub-01/eeg/sub-01_task-rest_eeg.*` with `_eeg.json`, `_channels.tsv`, plus `dataset_description.json` and `participants.tsv`

#### Scenario: Unsupported file format
- **WHEN** a mapped file has a format that cannot be read
- **THEN** the system reports the file and the reason, skips it, continues with the others, and exits with a non-zero status

### Requirement: Dry run
The system SHALL provide a dry-run mode that lists every source file with its planned BIDS path and any mapping problems, without writing any BIDS data.

#### Scenario: Dry run preview
- **WHEN** the user runs a conversion with the dry-run option
- **THEN** the planned source-to-BIDS path table is printed and the output directory is unchanged

### Requirement: Safe and idempotent re-runs
The system MUST NOT overwrite existing BIDS files unless the user explicitly requests it, and SHALL skip recordings that were already converted from an unchanged source.

#### Scenario: Re-run without overwrite
- **WHEN** a conversion is run twice with the same inputs and no overwrite option
- **THEN** the second run converts nothing, reports the recordings as skipped, and leaves existing files byte-identical

#### Scenario: Explicit overwrite
- **WHEN** the user passes the overwrite option
- **THEN** existing outputs for the selected recordings are replaced

### Requirement: Validation and reporting
The system SHALL produce a conversion report listing converted, skipped and failed recordings, and SHALL optionally run the BIDS validator on the output and include its result.

#### Scenario: Validation requested
- **WHEN** the user requests validation and the BIDS validator is available
- **THEN** the validator is run on the output and its errors and warnings are included in the report

#### Scenario: Validator unavailable
- **WHEN** validation is requested but no validator is installed
- **THEN** the system reports that validation was not performed rather than reporting success

### Requirement: Source data are never modified
The system MUST NOT modify or delete files in the source directory.

#### Scenario: Source untouched
- **WHEN** any conversion completes or fails
- **THEN** all source files are unchanged
