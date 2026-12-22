## Context

See proposal.md. The converter (`mieeg-to-bids-converter`) writes via MNE-BIDS, whose `write_raw_bids(anonymize=...)` shifts dates, removes header identifiers, and converts formats it cannot anonymize as copies.

## Goals / Non-Goals

**Goals:**
- Behave as MNE-BIDS anonymization does, and close the leaks introduced by this tool's own files and re-run logic.

**Non-Goals:**
- Removing dates altogether; byte-identical outputs; fixed archive timestamps; a post-conversion audit.
- Scrubbing subject, session or task labels, configured `participants` values, existing `participants.tsv` values, annotation texts, free-text comments in copied files, or files written by other tools.

## Decisions

- **Pass `anonymize={"daysback": N}` to `write_raw_bids`**, leaving `keep_his` and `keep_source` at their defaults (off). Alternative: remove all dates with our own scrubbing; rejected in favor of the established MNE-BIDS behavior, which keeps intervals between recordings.
- **Opt-in, with `DAYSBACK` as the option's required value.** One value applies to the whole run. Alternative: draw it automatically; rejected because later runs must reuse it, which would mean storing it.
- **`DAYSBACK` is never stored in the output**, since it reveals the real dates.
- **Report a too-small shift from our own check** of the shifted year, because MNE-BIDS warnings are suppressed during writing.
- **Manifest keyed by BIDS target for anonymized recordings**, with an `anonymized` flag, because source file names can contain names.
- **Existing output without that flag is a `conflict`**, so identified files are not silently skipped.
- **Anonymized `--overwrite` sets the recording's earlier data files aside, then removes them and their `scans.tsv` rows once the new write succeeds.** A failed write restores them; a killed process leaves them in a `.held-*` directory in the output. `write_raw_bids` only replaces files of the same name, so a format change (e.g. `.set` to BrainVision, `.ds` to FIF) would otherwise leave identified files.

## Risks / Trade-offs

- [Identifiers outside what MNE-BIDS scrubs stay] → listed in the README; users check before sharing.
- [Existing `participants.tsv` values are kept, even with `--overwrite`] → convert into a fresh directory when anonymizing a previously identified dataset.
- [User changes `DAYSBACK` between runs, making intervals inconsistent] → documented; not detectable without storing the value.
- [EDF headers cannot hold dates before 1985] → MNE-BIDS writes a 1985 placeholder; the shifted date is in `scans.tsv`.
