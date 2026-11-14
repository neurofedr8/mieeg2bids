## Purpose

Ensure converted datasets reveal no acquisition date or file creation time and are byte-reproducible from identical inputs.

## ADDED Requirements

### Requirement: No acquisition date in converted data
The system SHALL remove the recording's acquisition date and time from every converted data file, its sidecars, and BIDS tables, including the `acq_time` column of `*_scans.tsv`, which SHALL be `n/a` or absent.

#### Scenario: Source has a measurement date
- **WHEN** a source recording with a measurement date is converted
- **THEN** the output data header has no measurement date and `scans.tsv` shows no acquisition time for it

#### Scenario: Event timing preserved
- **WHEN** a recording with events is converted
- **THEN** event onsets and durations relative to the start of the recording are unchanged

### Requirement: No clock-derived identifiers in FIF headers
The system SHALL ensure FIF headers contain no timestamps, including those inside file or measurement identifiers and processing history, replacing them with deterministic values that do not depend on the conversion time.

#### Scenario: Reproducible FIF
- **WHEN** the same recording is converted twice at different times
- **THEN** the two FIF files are byte-identical

### Requirement: No timestamps in compressed archives
The system SHALL write any compressed output with fixed timestamps: gzip headers with a zero modification time and no stored filename, and zip or tar entries with a constant fixed time and normalized ownership and permissions.

#### Scenario: Gzip output
- **WHEN** a converted file is gzip-compressed
- **THEN** the gzip header modification time is zero and no original filename is stored

#### Scenario: Archive entries
- **WHEN** multiple files are packed in a zip or tar archive
- **THEN** all entries have the same fixed timestamp and the archive is identical across runs

### Requirement: No wall-clock dates in tool metadata
By default the system SHALL NOT write conversion date or time into the dataset, including the manifest, conversion report files stored in the dataset, and `dataset_description.json`.

#### Scenario: Dataset description
- **WHEN** a dataset is generated
- **THEN** `dataset_description.json` contains no date or time field derived from the conversion

### Requirement: Post-conversion audit
The system SHALL audit each converted recording for residual acquisition dates or creation times in headers, sidecars, tables and archive metadata, and MUST report any finding and fail that recording rather than leave it in the output.

#### Scenario: Residual date found
- **WHEN** the audit detects a date in a written file
- **THEN** the recording is marked failed, the offending file and field are reported, and the file is removed from the output

#### Scenario: Clean output
- **WHEN** no residual dates are found
- **THEN** the recording is reported as converted with the audit passed

### Requirement: Source untouched
The system MUST NOT modify the source file when removing dates; only the converted copy is altered.

#### Scenario: Source header intact
- **WHEN** conversion finishes
- **THEN** the source file's header and bytes are unchanged
