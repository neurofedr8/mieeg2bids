## Purpose

Make Cerca OPM-MEG recordings convertible to BIDS by reading them into MNE and writing FIF files with proper MEG metadata.

## ADDED Requirements

### Requirement: Read Cerca OPM-MEG recordings
The system SHALL read a Cerca OPM-MEG recording (`.cMEG`) together with its companion files, producing channel data, sampling frequency, channel names, types and units, and events from trigger channels, in an in-memory raw object usable by the BIDS writer. The `.cMEG` file, `_meg.json` (sampling frequency) and `_channels.tsv` (channel names, types, units) are required; `_HelmConfig.tsv`, `_SensorTransform.tsv` and `_SessionInfo.txt` are optional.

#### Scenario: Valid Cerca recording
- **WHEN** a mapped source is a valid `.cMEG` file with its required companion files
- **THEN** it is loaded with all channels, the correct sampling rate and data units, and is handled like any other MEG recording

#### Scenario: Required companion file missing
- **WHEN** `_meg.json` or `_channels.tsv` is absent
- **THEN** the system reports the missing file by name and skips that recording without aborting the others

#### Scenario: Corrupt data file
- **WHEN** the `.cMEG` file has inconsistent block headers or is unreadable
- **THEN** the system reports the file and the reason and skips the recording

### Requirement: Calibration to physical units
The system SHALL convert channels that have a calibration value (`V_nT`) in `_channels.tsv` from raw voltage to tesla, and SHALL leave channels without one unconverted. The resulting units SHALL be confirmed against a real recording.

#### Scenario: Calibrated OPM channels
- **WHEN** `_channels.tsv` provides `V_nT` for the OPM channels
- **THEN** their values are scaled to tesla and recorded with tesla units

#### Scenario: No calibration column
- **WHEN** `V_nT` is absent
- **THEN** the system warns that data are not calibrated and records the original units

### Requirement: Triggers and internal timestamp channel
The system SHALL derive events from channels typed as triggers, and MUST NOT write the recording's internal timestamp row as a data channel.

#### Scenario: Trigger channel present
- **WHEN** the channel table marks a channel as a trigger
- **THEN** its edges become events in the BIDS events output

#### Scenario: Timestamp row excluded
- **WHEN** a recording is converted
- **THEN** the BIDS channel list contains no timestamp channel

### Requirement: Sensor geometry and metadata
The system SHALL attach sensor positions and orientations, with their coordinate frame, from `_HelmConfig.tsv` (excluding unoccupied slots) or from a user-supplied sensor-layout file, and SHALL record OPM channels as MEG channels.

#### Scenario: Positions available
- **WHEN** `_HelmConfig.tsv` provides positions and orientations
- **THEN** they are stored in the FIF output and the BIDS `_coordsystem.json` reflects the coordinate frame

#### Scenario: Positions unavailable
- **WHEN** no geometry is available
- **THEN** the conversion proceeds, warns that geometry is missing, and omits geometry-dependent metadata

### Requirement: FIF output in BIDS
The system SHALL write Cerca recordings as FIF files in the BIDS `meg` folder, with `_meg.json` sidecar fields identifying the manufacturer as Cerca and the OPM sensor type, and `_channels.tsv`, such that the data can be reloaded with MNE.

#### Scenario: Round trip
- **WHEN** a Cerca recording is converted and the resulting FIF is read back
- **THEN** the data, channel names, sampling rate and events match those of the loaded source

### Requirement: Format confirmation against real data
The reader SHALL be validated with at least one real Cerca recording before the capability is considered complete.

#### Scenario: Sample-based test
- **WHEN** the test suite is run with the sample recording available
- **THEN** the reader tests pass against it
