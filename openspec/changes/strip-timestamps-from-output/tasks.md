## 1. Date removal

- [ ] 1.1 Implement a scrub step that drops measurement date and subject birthday on a copy of the raw object while keeping annotation times relative; verify unit tests that event onsets are unchanged and the source object is not modified
- [ ] 1.2 Ensure `scans.tsv` has no `acq_time` value after BIDS writing; verify with a converted fixture that has a measurement date
- [ ] 1.3 Investigate FIF file/measurement ID and processing-history timestamps in the pinned MNE version, and implement deterministic replacement; verify converting the same fixture twice at different times yields byte-identical FIF files

## 2. Compression and tool metadata

- [ ] 2.1 Implement the compression helper (gzip `mtime=0` no name; zip/tar fixed time and normalized ownership); verify tests read back headers/entries and compare bytes across runs
- [ ] 2.2 Route all compressed output through the helper; verify a converted `.fif.gz`/archive fixture has zero gzip mtime
- [ ] 2.3 Remove conversion dates from the manifest, stored report and `dataset_description.json`, and switch manifest change detection to size plus content hash; verify tests that no date appears and that a changed source is detected

## 3. Audit

- [ ] 3.1 Implement the audit (headers, JSON/TSV date patterns, gzip/zip/tar metadata); verify unit tests with deliberately dated files are caught
- [ ] 3.2 Integrate the audit into the convert stage so a failing recording is reported, removed from the output, and sets a non-zero exit status; verify with a fixture that injects a date
- [ ] 3.3 Verify end to end that a full conversion of fixtures passes the audit, source files are byte-unchanged, and two runs give identical output trees
- [ ] 3.4 Document the behavior and its trade-off in the README; verify the doc matches the CLI behavior
