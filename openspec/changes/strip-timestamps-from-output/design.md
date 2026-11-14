## Context

See proposal.md. The converter (`mieeg-to-bids-converter`) writes via MNE-BIDS. Dates can leak in: raw `info['meas_date']`; annotation `orig_time`; FIF `file_id`/`meas_id` (clock-based) and `proc_history`; `scans.tsv acq_time`; subject birthday/`subject_info` dates; gzip/zip/tar metadata; the planned manifest (mtime) and report.

## Goals / Non-Goals

**Goals:**
- Remove, not shift, dates; byte-reproducible outputs; verifiable via audit.

**Non-Goals:**
- Full anonymization of names or IDs; normalizing filesystem mtimes of output files (not embedded in file content); date shifting via `daysback`.

## Decisions

- **Remove by setting measurement date to `None` on an in-memory copy before writing**, and clear birthday/other date fields. Alternative: MNE-BIDS `daysback` anonymization; rejected because it keeps a (shifted) date and the request is for no date.
- **Annotations**: convert to times relative to first sample first, so removing `meas_date` does not shift events.
- **FIF identifiers**: after writing, rewrite the FIF identifier tags (file ID, measurement ID) with a deterministic value (e.g. hash of the BIDS path) via a small post-write step, or set them before writing if MNE allows. To be confirmed against the installed MNE version; the audit is the backstop.
- **Compression**: all compression goes through one helper that writes gzip with `mtime=0`, empty filename, and zip/tar with fixed `date_time`/`mtime` (e.g. 1980-01-01 for zip) and zeroed uid/gid. Alternative: shelling out to `gzip -n`; rejected for portability.
- **Audit**: read headers with MNE for meas_date/identifiers, parse TSV/JSON for date-like values (ISO-8601 patterns), inspect gzip header and archive entry metadata. Runs on every converted recording.
- **Tool metadata**: drop the conversion time from manifest and report; manifest keeps size and content hash (hash required, since mtime is no longer stored, with a cheap size check first). This changes the earlier plan to use size+mtime.

## Risks / Trade-offs

- [MNE/FIF writer re-stamps IDs on write] → post-write rewrite plus audit; pin tested MNE versions.
- [Some formats store dates in many places (e.g. EDF header start date)] → converted to FIF/other via MNE with `meas_date=None`; audit covers formats that are copied as-is, and a copied-as-is file with a date fails the audit unless re-encoded.
- [Date-like regex gives false positives] → limit scan to known date fields plus ISO-8601 in free-text sidecars, with a clear message.
- [Losing acquisition date hampers later analysis] → documented; dates stay in the private source data.
- [Hashing large files is slow] → hash only when size matches an existing manifest entry.

## Open Questions

- Should an opt-in flag preserve dates for private (non-shared) datasets? Default stays removal either way.
