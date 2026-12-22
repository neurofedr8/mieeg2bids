## Purpose

Let users anonymize converted datasets the way MNE-BIDS does.

## ADDED Requirements

### Requirement: Anonymization is opt-in
The system SHALL anonymize only when `--anonymize DAYSBACK` is given, where `DAYSBACK` is a positive whole number of days.

#### Scenario: Option absent
- **WHEN** a recording is converted without `--anonymize`
- **THEN** its dates and header information are kept

#### Scenario: Invalid value
- **WHEN** `DAYSBACK` is zero, negative or not a number
- **THEN** the command fails before converting anything

### Requirement: Recording dates are shifted
The system SHALL shift recording dates `DAYSBACK` days into the past, as MNE-BIDS does, and MUST NOT store `DAYSBACK` in the output.

#### Scenario: Source has a measurement date
- **WHEN** a dated recording is anonymized
- **THEN** `scans.tsv` shows the shifted date

#### Scenario: Original date absent
- **WHEN** a dated recording is anonymized into an empty output directory
- **THEN** its measurement date appears in no output file name, text file or binary header

#### Scenario: EDF header
- **WHEN** an EDF recording is anonymized
- **THEN** its header holds the 1985 placeholder date and `scans.tsv` holds the shifted date

#### Scenario: Source has no measurement date
- **WHEN** an undated recording (e.g. Cerca) is anonymized
- **THEN** it is converted and no date is introduced

#### Scenario: Event timing preserved
- **WHEN** a recording with events is anonymized
- **THEN** event onsets and durations relative to the start of the recording are unchanged

#### Scenario: Shift too small
- **WHEN** the shifted date is not before 1925
- **THEN** the recording is converted and the report asks for a larger `DAYSBACK`

### Requirement: Header identifiers are removed
The system SHALL remove subject and experimenter information from converted recordings to the extent MNE-BIDS anonymization does.

#### Scenario: Named subject
- **WHEN** a recording whose header holds a subject name and ID is anonymized
- **THEN** neither appears in the output

### Requirement: No source file names in the manifest
The system SHALL NOT store the source file name of an anonymized recording in the output.

#### Scenario: Source name identifies a person
- **WHEN** a source file whose name contains a person's name is anonymized
- **THEN** the manifest does not contain that name

### Requirement: Earlier identified output is not silently kept
The system SHALL report a `conflict` for an existing target that it did not record as anonymized, unless `--overwrite` is given. When anonymizing with `--overwrite`, the system SHALL leave no earlier data file or `scans.tsv` row of that recording behind.

#### Scenario: Re-run adding anonymization
- **WHEN** a dataset converted without `--anonymize` is converted again with it
- **THEN** the recording is reported as `conflict` and the exit status is non-zero

#### Scenario: Overwrite changes the file format
- **WHEN** identified output is overwritten with anonymization and the new data file has a different extension
- **THEN** the earlier data files and their `scans.tsv` row are removed

#### Scenario: Re-run of anonymized output
- **WHEN** an unchanged recording already anonymized is converted again
- **THEN** it is skipped

### Requirement: Source untouched
The system MUST NOT modify source files when anonymizing.

#### Scenario: Source intact
- **WHEN** conversion finishes
- **THEN** the source files are byte-unchanged
