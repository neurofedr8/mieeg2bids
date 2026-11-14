## Why

The converter must place every recording in BIDS under the right subject, session, task and run. Some entities can be read from source file headers; the rest must come from the source filename, whose convention is lab-specific. Users need one explicit, declarative way to say how those entities are extracted, with safe defaults and clear errors, without writing code.

## What Changes

- Entities not available from the source file headers are specified in the configuration as a regular expression with named capture groups: `subject` and `task` required, `session` and `run` optional.
- When a mapping rule has no regex, the entities are extracted from BIDS-style `key-label` tokens in the filename (e.g. `sub-01_ses-02_task-rest_run-3_raw.fif`), in any order.
- Entity resolution order is defined: values supplied by file headers first, regex captures (or key-label tokens) for the rest, with a reported error when both exist and disagree.
- The config is validated up front: the regex must compile, define the required groups, and match optional example filenames given in the config.
- Extracted labels are validated against BIDS label rules; files with missing, invalid, conflicting or unparseable entities are reported and not converted.
- Entities are derived from the filename, never from parent directory names.

This supersedes the former `extract-entities-from-filename` change, which is merged here.

## Capabilities

### New Capabilities
- `entity-regex-config`: Extraction, configuration and validation of `subject`, `session`, `task` and `run` from source filenames (regex or key-label tokens) and file headers, with precedence and error reporting.

### Modified Capabilities
<!-- None in openspec/specs; this refines rule matching in the unarchived `conversion-mapping` capability of `mieeg-to-bids-converter`. -->

## Impact

- Code: mapping config schema and loader, entity resolution in the plan stage of the planned `mieeg2bids` package.
- No new dependencies (standard `re`).
- Depends on `mieeg-to-bids-converter`.
