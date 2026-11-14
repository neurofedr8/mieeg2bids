## Purpose

Identify preprocessed MEG files and place them in the BIDS dataset next to raw data, labelled by the processing applied, so that raw and processed versions coexist without duplication.

## ADDED Requirements

### Requirement: Detect preprocessing from FIF header by default
The system SHALL, by default, determine the preprocessing applied to a FIF source file from its processing history (distinguishing at least SSS and tSSS), and SHALL treat a file with no processing history as raw.

#### Scenario: tSSS file
- **WHEN** a FIF file's processing history records a temporal SSS step
- **THEN** the file is classified as preprocessed with step `tsss`

#### Scenario: Raw file
- **WHEN** a FIF file has no processing history
- **THEN** it is classified as raw and gets no `proc-` entity

### Requirement: Filename-suffix detection mode
The system SHALL provide a command-line option selecting suffix-based detection, in which steps are derived from trailing filename tokens (`_sss`, `_tsss`, `_mc`, `_quat`, `_trans`, `_ave`, case-insensitive, after any split suffix), and the header is not consulted.

#### Scenario: Suffix mode
- **WHEN** suffix detection is selected and the filename is `rest_tsss_mc.fif`
- **THEN** the steps are `tsss` then `mc`, regardless of the header

### Requirement: Suffix hints for steps not recorded in the header
In header mode, the system SHALL additionally use filename tokens for steps that the header does not record (movement compensation, head-position outputs, averaging), appending them after header-derived steps in filename order.

#### Scenario: Header plus suffix
- **WHEN** the header records tSSS and the filename ends in `_mc`
- **THEN** the steps are `tsss` then `mc`

### Requirement: Conflicts between evidence
The system SHALL report a file as conflicting, and MUST NOT convert it, when its filename claims a header-recorded step (SSS or tSSS) that its header does not contain, or the reverse for a different SSS variant.

#### Scenario: Name says tSSS, header says SSS
- **WHEN** the filename ends in `_tsss` but the header records only SSS
- **THEN** the file is reported as conflicting and is not converted

### Requirement: The proc entity
The system SHALL name each preprocessed file with a `proc-<label>` entity, where the label is the applied steps in order joined by `+`, using only characters valid in a BIDS label, and SHALL NOT add a `proc` entity to raw files.

#### Scenario: Successive steps
- **WHEN** steps `tsss` then `mc` were applied
- **THEN** the file is named with `proc-tsss+mc`

#### Scenario: Validator accepts label
- **WHEN** a dataset containing `proc-tsss+mc` files is validated
- **THEN** the validator reports no filename error for the label

### Requirement: Side-by-side placement
The system SHALL write preprocessed and raw files of the same recording in the same `meg/` directory of the raw BIDS dataset, and MUST NOT create a separate derivatives dataset or duplicate shared sidecar content unnecessarily.

#### Scenario: Raw and filtered
- **WHEN** a recording has both a raw and a tSSS file
- **THEN** the output has `..._meg.fif` and `..._proc-tsss_meg.fif` in the same folder, with consistent subject, session, task and run

### Requirement: Preprocessed files without a raw partner
The system SHALL convert a preprocessed file even if no raw file for the same recording is present, using the same entities and the `proc-` label.

#### Scenario: Only filtered data exported
- **WHEN** the source contains `rest_tsss.fif` and no `rest.fif`
- **THEN** the output contains the file with `proc-tsss` and the conversion succeeds

### Requirement: Pairing with raw partner
The system SHALL pair a preprocessed file with a raw file of the same recording, found by removing processing suffixes and the split suffix from the preprocessed filename, and SHALL give both the same run and other entities.

#### Scenario: Run consistency
- **WHEN** a raw file and its filtered counterpart exist
- **THEN** they receive identical run entities in the output

### Requirement: Split files
The system SHALL treat FIF files split into parts (`name.fif`, `name-1.fif`, …) as one recording, converting it once, and SHALL NOT create separate recordings from the parts.

#### Scenario: Three-part recording
- **WHEN** a source has `rest.fif`, `rest-1.fif` and `rest-2.fif`
- **THEN** one recording is converted, and the parts are not reported as separate files

### Requirement: Non-raw file types
The system SHALL report any file (for example an averaged evoked file) that cannot be read as continuous raw data as unsupported, and MUST NOT convert it silently or write it as raw data.

#### Scenario: Averaged file
- **WHEN** a file with an `_ave` suffix cannot be read as continuous data
- **THEN** it is reported as unsupported with the reason, other files are still converted, and the exit status is non-zero

### Requirement: Collision awareness
The system SHALL include the `proc` entity when detecting duplicate target paths, so a raw file and its processed version are not reported as colliding.

#### Scenario: No false collision
- **WHEN** raw and `proc-tsss` files of one recording are planned
- **THEN** no collision is reported
