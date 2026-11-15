## Purpose

Produce a complete, validator-friendly BIDS dataset skeleton on every conversion, with clearly marked placeholders where information could not be derived, so users know exactly what remains to be filled in.

## ADDED Requirements

### Requirement: Placeholder dataset files
The system SHALL ensure the output dataset contains `dataset_description.json`, `README`, `CHANGES`, `participants.tsv` and `participants.json`, filling every value it cannot derive or obtain from the configuration with a placeholder that begins with `TODO`.

#### Scenario: No metadata supplied
- **WHEN** a dataset is converted with no configuration file
- **THEN** `dataset_description.json` has a placeholder `Name`, a placeholder author entry and a valid `BIDSVersion`, and `README` and `CHANGES` contain `TODO` text

#### Scenario: Metadata supplied in configuration
- **WHEN** the configuration provides a dataset name and authors
- **THEN** `dataset_description.json` uses them and does not contain a placeholder for those fields

### Requirement: Participants files
The system SHALL list every converted subject in `participants.tsv`, with columns for attributes from the configuration and `n/a` for unknown values, and SHALL write `participants.json` with a description entry for each column.

#### Scenario: Subjects without attributes
- **WHEN** two subjects are converted and no attributes are configured
- **THEN** `participants.tsv` lists both subjects and `participants.json` exists

### Requirement: Placeholders never overwrite edits
The system MUST NOT modify a dataset-level file that already exists with content the user may have edited; re-running a conversion SHALL leave such files byte-identical, and new subjects SHALL still be appended to `participants.tsv`.

#### Scenario: Edited description preserved
- **WHEN** the user replaces the placeholder `Name` in `dataset_description.json` and re-runs the conversion
- **THEN** the edited value is unchanged after the re-run

#### Scenario: New subject added
- **WHEN** a re-run converts a subject not yet in `participants.tsv`
- **THEN** that subject is added and existing rows are unchanged

### Requirement: Placeholders are reported
The system SHALL list in the conversion report each dataset-level file that still contains placeholders, so that users can complete them.

#### Scenario: Report lists TODO files
- **WHEN** a conversion finishes with placeholder values in `README`
- **THEN** the report names `README` as needing completion

### Requirement: No dates in placeholder files
Placeholder files MUST NOT contain the conversion date or time.

#### Scenario: CHANGES file
- **WHEN** the `CHANGES` placeholder is generated
- **THEN** it contains a version entry with `TODO` text and no date
