## Context

See proposal.md. Reference behavior from `ln2t/meg2bids`: it classifies by filename only (strips `_tsss`, `_sss`, `_mc`, `_quat`, `_trans`, `_ave`/`_av` and the split suffix), pairs by base name, groups split parts, and deduplicates primary/secondary files by `(meas_date, first_samps[0])`. It copies filtered files into a derivatives tree and numbers derivative runs from the filename, which can disagree with raw runs. The user has limited MEG preprocessing expertise, so detection rules are made explicit and verifiable on fixtures.

## Goals / Non-Goals

**Goals:**
- Accurate, header-based detection by default, with a suffix mode as fallback.
- One raw BIDS dataset containing raw and processed files with consistent entities.

**Non-Goals:**
- Running MaxFilter or any preprocessing.
- Supporting evoked/averaged files as BIDS raw data (reported unsupported for now).
- Non-FIF formats (their processed-state detection is out of scope).

## Decisions

- **Header detection reads MNE's `info['proc_history']`** (SSS info and temporal-SSS settings) to derive `sss` or `tsss`. Which fields exactly distinguish tSSS from SSS is verified on fixtures during implementation. Alternative: parse the file tags directly; rejected as MNE exposes it.
- **Step label order**: header-derived steps first (in recorded order), then suffix-derived steps in filename order. Joined with `+`. Alternative: filename order only; rejected because it fails when names omit steps. Risk noted below.
- **Header vs suffix**: header is authoritative for SSS/tSSS; suffix is authoritative for steps the header cannot show. A suffix naming an SSS variant that the header contradicts is a reported conflict, not resolved silently.
- **CLI option `--proc-detect {header,suffix}`** (default `header`); also available as a config option.
- **Entity extraction runs on the stem with processing suffixes and split suffix removed**, so `rest_tsss-1.fif` yields the same entities as `rest.fif` (works with `regex-entity-config`).
- **Pairing key** = (session, stem without processing and split suffixes). Used for run consistency: run is assigned to the recording (raw plus all processed variants) as a group, then reused, fixing meg2bids's per-file run inconsistency. Not required for conversion.
- **Split handling**: group `name.fif`, `name-N.fif`; pass only the first part to MNE (which reads the rest); dedupe primary/secondary with the header fingerprint as meg2bids does, since it works on mislabeled parts.
- **Placement**: all files use one BIDSPath scheme in `meg/`, with `processing=<label>` for processed files; shared sidecars (`channels`, `coordsystem`, etc.) are written once per recording where MNE-BIDS allows. Whether processed files need their own sidecars (channel set can differ after SSS) is verified with the BIDS validator on fixtures.
- **Averages**: attempt to read as raw; if that fails, report unsupported. Alternative: copy as-is; rejected until BIDS validity is confirmed.
- **`+` in labels**: believed valid in BIDS labels; confirmed with the validator in tests.

## Risks / Trade-offs

- [`proc_history` layout differs across MaxFilter versions or Neuromag systems] → test with real files from more than one version; fall back to suffix mode.
- [Step order for combined labels is ambiguous] → documented rule; tests lock it; user can switch to suffix mode for filename order.
- [Maxshield files need special read options] → allow it as MNE does, with a warning.
- [SSS changes channel info, so shared sidecars may be wrong] → verify on fixtures; write separate sidecars if needed.
- [Header fingerprint dedup can merge distinct files] → only applied within one group of split-looking names.

## Open Questions

- Which exact `proc_history` fields identify tSSS across the MaxFilter versions in use? Settled with real sample files in the first detection task.
