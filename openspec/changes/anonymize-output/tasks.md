## 1. Anonymization

- [x] 1.1 Add `--anonymize DAYSBACK` with value validation and pass it to `write_raw_bids`; verify tests on FIF, BrainVision and EDF fixtures that the shifted date is in `scans.tsv`, header identifiers are absent, and invalid values are rejected
- [x] 1.2 Report a shifted date that is not before 1925; verify with a small `DAYSBACK`
- [x] 1.3 Key the manifest by BIDS target for anonymized recordings; verify no source name remains, and unchanged recordings are skipped
- [x] 1.4 Report existing non-anonymized output as `conflict` unless `--overwrite`; verify with a converted fixture
- [x] 1.5 Document the option and what it does not cover in the README

## 2. Remaining verification

- [ ] 2.1 Test that without `--anonymize` dates and header information are kept
- [ ] 2.2 Test that event timing is unchanged and source files are byte-unchanged after anonymizing
- [ ] 2.3 Test the EDF placeholder header date
- [ ] 2.4 Test anonymizing an undated Cerca fixture
- [ ] 2.5 Run `--anonymize` on real recordings, including Cerca, and inspect the output for identifiers

## 3. Date leaks

- [x] 3.1 Remove a recording's earlier data files and `scans.tsv` row on anonymized `--overwrite`; verify by overwriting identified EDF output from a BrainVision source
- [x] 3.2 Make the leak test search every date encoding (ISO, `YYYYMMDD`, EDF header forms, FIF measurement-date tag), including a MEG FIF fixture
- [ ] 3.3 Remove "No dates or times are written" from the README and the `placeholders.py` docstring's reference to the dropped timestamp-removal requirements
