## Purpose

Let users describe, without writing code, how minimally structured source files map to BIDS entities, datatypes and dataset metadata.

## ADDED Requirements

### Requirement: Declarative mapping configuration
The system SHALL read a configuration file that defines, for source files matched by glob or regular-expression patterns, the BIDS subject, session, task, acquisition and run entities, the datatype, and dataset-level metadata (name, authors, license, BIDS version).

#### Scenario: Entities extracted from path
- **WHEN** a pattern captures `S(\d+)` from a filename and maps it to the subject entity
- **THEN** the recording is assigned that subject label in the BIDS output

#### Scenario: Invalid configuration
- **WHEN** the configuration is malformed or references an unknown entity
- **THEN** the system exits before converting anything with an error identifying the offending entry

### Requirement: Unmapped and ambiguous files
The system SHALL report source files that match no rule and files that match more than one rule, and MUST NOT convert either silently.

#### Scenario: File matches two rules
- **WHEN** a file matches two mapping rules
- **THEN** the system reports the ambiguity and does not convert the file

#### Scenario: File matches no rule
- **WHEN** a recognised raw file matches no rule
- **THEN** it is listed as unmapped in the dry-run and report

### Requirement: Collision detection
The system SHALL detect when two source files would map to the same BIDS path and refuse to convert them.

#### Scenario: Duplicate target
- **WHEN** two files map to identical entities and datatype
- **THEN** both are reported as colliding and neither is written

### Requirement: Optional participant and event metadata
The system SHALL accept optional participant attributes (e.g. age, sex, handedness) and event-name mappings in the configuration and write them to `participants.tsv` and events outputs.

#### Scenario: Participant attributes supplied
- **WHEN** the configuration provides age and sex for subject `01`
- **THEN** `participants.tsv` contains these values for `sub-01`
