## Context

See proposal.md. The planner already works from a `Config` object whose rules carry a `regex` and a `datatype`, and the CLI requires `--config`. `datatype` is currently mandatory per rule. MNE-BIDS writes `dataset_description.json` (with the name and authors it is given) and `participants.tsv` while writing recordings, and infers the datatype itself when none is passed to `write_raw_bids`. The `heudiconv` DICOM converter is the model for placeholder dataset files; its exact placeholder texts are not reproduced here and our own wording is used.

## Goals / Non-Goals

**Goals:**
- A usable one-command conversion, with a config file only for extras.
- Datatype from the data, overridable.
- A dataset skeleton the user can finish by editing text files.

**Non-Goals:**
- Flags for dataset metadata, participants or event names.
- Inferring datatype for formats whose channel types are unreliable (e.g. intracranial EDF labelled `eeg`); users pass `--datatype`.
- Validating placeholder completeness beyond reporting `TODO` presence.

## Decisions

- **`--regex` builds a one-rule `Config` in memory; `--config` is optional.** With both, `--regex` replaces `rules` only. With neither, a single regex-less rule gives the key-label default. Alternative: make the two mutually exclusive; rejected because participants and event names need the file.
- **`datatype` becomes optional on a rule; `None` means infer.** The planner opens each recording lazily (non-preloaded) to read channel types and applies the inference rule, then builds the BIDS path. Alternative: infer only at write time via MNE-BIDS; rejected because `--dry-run` must show final paths and collisions depend on the datatype.
- **Inference mirrors MNE-BIDS's rule in our own small function** (MEG over EEG; intracranial over EEG; MEG plus intracranial is ambiguous) with a test that fails if MNE-BIDS behavior diverges. Importing its private `_handle_datatype` is rejected as fragile. A registry hint (extension to datatype, e.g. `.cmeg` gives `meg`) avoids loading a whole recording when the extension already implies the datatype.
- **`--datatype` applies to all recordings, and the planner still opens each recording** (except where an extension hint applies) to check the channels against it, because MNE-BIDS refuses a datatype whose channels are absent and stores `eeg`/`ieeg` as `meg` when MEG channels are present; the plan reflects the final datatype so dry-run paths are correct. A recording whose channels do not fit is `invalid`, so it is never half-written.
- **`--ieeg-type seeg|ecog|dbs` retypes `eeg`-typed channels for an `ieeg` override.** MNE-BIDS rejects `ieeg` for channels typed `eeg`, which is how intracranial EDF files usually arrive, so a conversion needs an explicit statement of what the channels are. Alternatives: assume `seeg` (mislabels ECoG grids) or only report (such files could not be converted). The retyping is applied to the in-memory recording at write time, never to the source, and is noted in the plan and report.
- **Placeholder writer runs after conversion, creating only missing files.** `dataset_description.json` is created before conversion (as now) with placeholders for missing config values. `README`, `CHANGES`, `participants.json` are created if absent. Existing files are never rewritten, except that new subjects are appended to `participants.tsv`. Alternative: regenerate on every run; rejected because it would destroy user edits.
- **Placeholder detection for the report** scans the dataset-level files for the `TODO` marker.
- **Placeholders carry no dates** (see `strip-timestamps-from-output`); `CHANGES` has a version line without a date.
- **Shell friendliness:** the README documents single-quoting regexes; the existing config `examples` check has no CLI equivalent in this change.

## Risks / Trade-offs

- [Inference opens every file during planning, slowing dry-runs on large trees] → lazy reads of headers only, extension hints, and a note that `--datatype` skips inference.
- [A wrong inference silently picks the wrong datatype for some formats] → ambiguity and undeterminable cases are errors, and `--datatype` is documented for formats with unreliable channel types.
- [`TODO` strings pass the validator but are mistaken for real metadata when shared] → the report lists them every run.
- [BIDS validator requires non-empty `Name` and `BIDSVersion` but may warn on placeholder authors or license] → warnings are acceptable; confirm with the validator when available.
- [Replacing config rules with `--regex` may surprise users who expected a merge] → documented, and a note is printed when `--regex` makes the configuration's rules unused.

## Open Questions

- Whether `README`/`CHANGES` placeholder wording should follow heudiconv's verbatim (not verified here); our own wording is used unless the user prefers otherwise.
