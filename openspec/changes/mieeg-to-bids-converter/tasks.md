## 1. Project setup

- [x] 1.1 Create `pyproject.toml`, `src/mieeg2bids/` package and `tests/`; verify `pip install -e .` and `pytest` (empty) succeed
- [x] 1.2 Add dependencies (`mne`, `mne-bids`, `pyyaml`, `pydantic`) and dev tooling (pytest, ruff); verify `ruff check` and `pytest` run
- [x] 1.3 Add a CLI entry point `mieeg2bids --help`; verify the help output lists `convert` and `--dry-run`

## 2. Mapping configuration

- [x] 2.1 Implement the config schema and loader; verify unit tests for valid config and for malformed/unknown-entity errors
- [x] 2.2 Implement file discovery and rule matching with entity extraction from patterns; verify tests for captured entities, unmapped files and ambiguous matches
- [x] 2.3 Implement the plan stage with BIDS path collision detection; verify a test with two files mapping to the same path reports both and writes nothing
- [x] 2.4 Support participant attributes and event-name mappings in config; verify the parsed values appear in the plan

## 3. Conversion core

- [x] 3.1 Implement the reader registry with a default `mne.io.read_raw` reader; verify a synthetic EEG file loads through it
- [x] 3.2 Implement conversion with `write_raw_bids` for EEG, MEG and iEEG, plus dataset_description and participants; verify tests on synthetic fixtures produce the expected files
- [x] 3.3 Implement dry-run output; verify the output directory is unchanged and the path table is printed
- [x] 3.4 Implement the manifest, skip-unchanged and `--overwrite` behavior; verify a second run skips and leaves files byte-identical, and overwrite replaces them
- [x] 3.5 Implement per-file error handling, the conversion report and exit status; verify an unreadable file is reported while others convert and the exit code is non-zero
- [x] 3.6 Implement optional BIDS validator integration; verify results are reported when present and "not performed" when the executable is absent
- [x] 3.7 Add a test asserting source files are unchanged after success and failure

## 4. Cerca OPM-MEG support

- [ ] 4.1 Obtain a real Cerca sample recording with its companion files and compare the documented block layout and `V_nT` scaling with the OPyM and FieldTrip readers; verify the sample loads in a scratch script and record findings (including timestamp-row encoding and date content of `_SessionInfo.txt`/`_meg.json`) in design.md
- [ ] 4.2 Implement the `.cMEG` block reader and companion-file parsing (`_meg.json`, `_channels.tsv`) returning an `mne.io.Raw` with channel names/types, sampling rate and calibrated units; verify unit tests on a synthetic big-endian fixture and on the real sample
- [x] 4.3 Drop the internal timestamp row and derive events from trigger channels; verify tests that the channel list has no timestamp and trigger edges become events
- [x] 4.4 Add sensor positions/orientations and coordinate frame from `_HelmConfig.tsv` (skipping unoccupied slots), with an optional user layout file; verify tests for the present and missing-geometry cases (warning on missing)
- [x] 4.5 Register the reader and write FIF into BIDS with Cerca manufacturer/OPM sidecar fields; verify a round-trip test reloads matching data, channels and events
- [x] 4.6 Handle missing required companion files and corrupt block headers with clear errors; verify a test with a missing `_channels.tsv` skips only that recording
- [x] 4.7 Verify no dates from the Cerca timestamp row, `_SessionInfo.txt` or `_meg.json` reach the output; verify with a fixture containing dates
- [ ] 4.8 Run the BIDS validator on a converted Cerca dataset; verify no validator errors

## 5. Documentation and wrap-up

- [x] 5.1 Write a README with an example mapping config and usage for EEG, iEEG and Cerca OPM; verify the example config runs end to end on the test fixtures
- [x] 5.2 Run the full test suite and linting in a clean environment; verify all pass
