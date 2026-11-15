## Purpose

Derive the BIDS subject, session, task and run of each recording from file headers and the source file name, with the filename extraction configurable by regular expression, so recordings are placed correctly in the BIDS dataset.

## ADDED Requirements

### Requirement: Regex with named capture groups
The system SHALL accept in a mapping rule a regular expression with named capture groups `subject`, `task`, `session` and `run`, where `subject` and `task` are required and `session` and `run` are optional, and SHALL apply it to the file's path relative to the source directory, so that the regex both selects the files of the rule and extracts their entities.

#### Scenario: All groups captured
- **WHEN** the regex `^S(?P<subject>\d+)_(?P<session>\d+)_(?P<task>[a-z]+)_(?P<run>\d+)\.` is applied to `S12_02_rest_1.edf`
- **THEN** subject=`12`, session=`02`, task=`rest`, run=`1`

#### Scenario: Optional groups absent
- **WHEN** the regex defines only `subject` and `task` groups
- **THEN** the recording has no session or run entity

#### Scenario: Optional group did not participate
- **WHEN** the regex has an optional `session` group that does not match in a given filename
- **THEN** that recording has no session entity

### Requirement: Configuration validation
The system SHALL validate each configured regex before any conversion starts, and MUST fail with an error naming the rule if the regex does not compile, lacks the `subject` or `task` group, or contains unknown group names.

#### Scenario: Missing required group
- **WHEN** a regex has no `task` group
- **THEN** the system exits before converting anything and names the rule and the missing group

#### Scenario: Invalid regex
- **WHEN** a regex has a syntax error
- **THEN** the system exits with the error location and rule name

### Requirement: Example-based checks
The system SHALL allow a rule to list example filenames with their expected entities, and SHALL verify them when the configuration is loaded.

#### Scenario: Example mismatch
- **WHEN** an example filename does not yield its expected entities
- **THEN** the system exits with an error showing expected and actual entities

### Requirement: Precedence of header-derived values
When a source file header provides a value for an entity, the system SHALL use it and SHALL apply the regex only to entities the headers do not provide; if both provide a value and they differ, the system SHALL report a conflict and MUST NOT convert that file.

#### Scenario: Header supplies subject
- **WHEN** the header provides a subject and the regex captures task, session and run
- **THEN** the subject comes from the header and the other entities from the regex

#### Scenario: Header and regex disagree
- **WHEN** the header gives subject `01` and the regex captures subject `02`
- **THEN** the file is reported as conflicting and is not converted

### Requirement: Captured labels validated
The system SHALL validate captured values as BIDS labels (alphanumeric; `run` an unsigned integer with zero-padding preserved) and report files that fail.

#### Scenario: Invalid label captured
- **WHEN** the `subject` group captures `01_a`
- **THEN** the file is reported with an invalid subject label and is not converted

### Requirement: No match
The system SHALL report a recording whose relative path matches no rule's regex, and MUST NOT convert it.

#### Scenario: Regex does not match
- **WHEN** the file's relative path does not match any rule's regex
- **THEN** the file is listed as unmapped in dry-run and the report

### Requirement: Key-label default extraction
When a mapping rule defines no regex, the system SHALL extract `subject`, `session`, `task` and `run` from underscore-separated `key-label` tokens (`sub-`, `ses-`, `task-`, `run-`) in the filename, regardless of token order and of any other tokens, suffixes or extensions.

#### Scenario: All four entities present
- **WHEN** the filename is `sub-01_ses-02_task-rest_run-3_raw.fif`
- **THEN** subject=`01`, session=`02`, task=`rest`, run=`3`

#### Scenario: Tokens in different order
- **WHEN** the filename is `task-rest_sub-01_run-1.ds`
- **THEN** subject=`01`, task=`rest`, run=`1` and no session is assigned

### Requirement: Required and optional entities
The system SHALL require `subject` and `task` and treat `session` and `run` as optional, omitting an absent optional entity from the BIDS filename and directory structure; a file missing a required entity MUST be reported and not converted.

#### Scenario: Optional entities absent
- **WHEN** only `sub-01_task-rest` can be determined
- **THEN** the output path has no `ses-` folder and no `run-` entity

#### Scenario: Required entity missing
- **WHEN** neither headers nor filename provide `subject` or `task`
- **THEN** the file is reported as having missing entities and is not converted

### Requirement: Conflicting duplicate tokens
The system SHALL report a file in which the same key-label entity appears more than once with different values, and MUST NOT guess which value to use.

#### Scenario: Conflicting subject
- **WHEN** a filename contains both `sub-01` and `sub-02`
- **THEN** the file is reported as ambiguous and not converted

### Requirement: Filename only
The system SHALL derive key-label entities from the filename, not from parent directory names or file contents. A rule's regex acts on the relative path, so only a regex that the user writes to include a directory can use directory names.

#### Scenario: Directory name ignored
- **WHEN** the file is in a folder `sub-99/` but the filename says `sub-01_task-rest`
- **THEN** subject=`01`
