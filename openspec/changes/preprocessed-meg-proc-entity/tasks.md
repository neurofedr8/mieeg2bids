## 1. Classification

- [ ] 1.1 Obtain or generate sample FIF files (raw, SSS, tSSS, movement-compensated, split) and record which `proc_history` fields identify each; verify with a scratch script and document in design.md
- [ ] 1.2 Implement header-based detection returning ordered steps; verify unit tests for raw, SSS and tSSS fixtures
- [ ] 1.3 Implement suffix tokenization (case-insensitive, split suffix removed first) and the `--proc-detect` option with config equivalent; verify tests for each mode and `rest_tsss_mc.fif`
- [ ] 1.4 Combine header steps with suffix hints for unrecorded steps in the defined order, and detect header/suffix conflicts; verify tests including the name-says-tSSS/header-says-SSS case

## 2. Pairing, splits and planning

- [ ] 2.1 Strip processing and split suffixes before entity extraction; verify `rest_tsss-1.fif` and `rest.fif` yield the same entities
- [ ] 2.2 Group split files into one recording and apply primary/secondary dedup; verify a three-part fixture is converted once
- [ ] 2.3 Pair processed files with raw partners and assign runs per recording group; verify raw and filtered counterparts get identical runs
- [ ] 2.4 Add `proc` to the plan's BIDS paths and collision detection; verify no collision for raw plus `proc-tsss`, and a collision for two identical `proc` labels

## 3. Writing and reporting

- [ ] 3.1 Write processed files with `processing=<label>` into the raw `meg/` directory next to raw files; verify the output tree has both without a `derivatives/` folder
- [ ] 3.2 Convert processed files with no raw partner; verify a fixture with only a tSSS file converts
- [ ] 3.3 Determine whether processed files need their own sidecars and implement it; verify the BIDS validator passes on a dataset with raw, `proc-tsss` and `proc-tsss+mc` files
- [ ] 3.4 Report non-raw files (e.g. averaged) as unsupported with exit status non-zero while converting others; verify with an evoked fixture
- [ ] 3.5 Include the detected steps and conflicts in the dry-run output and report; verify an end-to-end dry-run
- [ ] 3.6 Document detection modes, label rules and limitations in the README; verify the examples run on the fixtures
