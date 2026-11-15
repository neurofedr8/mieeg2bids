## 1. CLI and configuration

- [x] 1.1 Make `--config` optional and add `--regex` and `--datatype` (choices `eeg`, `meg`, `ieeg`) to `convert`; verify `mieeg2bids convert --help` lists them (plus `--ieeg-type seeg|ecog|dbs`, valid only with `--datatype ieeg`) and an invalid `--datatype` exits with the valid values
- [x] 1.2 Build an in-memory single-rule configuration from `--regex` (validated like a configured regex) and make `datatype` optional on rules; verify tests for a valid regex, a bad regex, and a regex missing `subject`/`task` exiting before conversion
- [x] 1.3 Combine `--regex` with `--config` (regex replaces rules, other sections kept) and default to key-label extraction when neither is given; verify tests for both combinations including participant attributes in `participants.tsv`

## 2. Datatype inference

- [x] 2.1 Implement the channel-type inference function (MEG, intracranial, EEG, ambiguity, none found) mirroring MNE-BIDS; verify unit tests for each case and a test comparing against MNE-BIDS's behavior on the same channel sets
- [x] 2.2 Use inference in the plan stage with lazy header reads, extension hints, and `--datatype` override including `--ieeg-type` retyping of `eeg`-typed channels; verify dry-run shows inferred datatype in the planned paths for EEG, iEEG and MEG fixtures
- [x] 2.3 Report ambiguous and undeterminable recordings as invalid with the `--datatype` hint, and reflect MNE-BIDS's MEG-overrides-EEG storage in the plan; verify tests for a MEG+iEEG recording, an EEG recording that also has MEG channels, and `--datatype ieeg` on `eeg`-typed channels with and without `--ieeg-type`

## 3. Placeholder dataset files

- [x] 3.1 Implement placeholder `dataset_description.json` fields (name, authors, license placeholders; valid BIDS version), using config values when present; verify tests with and without config metadata
- [x] 3.2 Create `README`, `CHANGES` (no date) and `participants.json` when absent, and make `participants.tsv` list all converted subjects with `n/a` for unknown values; verify a minimal run produces all five files
- [x] 3.3 Guarantee existing dataset-level files are never overwritten and new subjects are appended on re-runs; verify a test that edits `Name`, re-runs with an additional subject, and finds the edit intact and the subject added
- [x] 3.4 List placeholder-containing files in the conversion report; verify a minimal run names the placeholder files and a fully configured run does not name `dataset_description.json`
- [x] 3.5 Verify placeholder files contain no date or time with a test scanning them

## 4. Documentation and wrap-up

- [x] 4.1 Update the README (regex-only usage, quoting advice, datatype inference and override, placeholders, config file as optional extras); verify the documented command runs on the test fixtures
- [x] 4.2 Run the full test suite and linting in a clean environment; verify all pass
