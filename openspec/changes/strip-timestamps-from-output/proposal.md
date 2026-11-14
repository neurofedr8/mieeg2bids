## Why

Acquisition dates and file creation times are identifying information and also make outputs non-reproducible (identical inputs yield different bytes). Raw EEG/MEG headers carry a measurement date, FIF files embed file/measurement IDs derived from the clock, and compressed archives (gzip, zip, tar) store modification times. The converted dataset should contain none of these.

## What Changes

- The conversion step removes the acquisition date from converted data (header measurement date, derived annotation reference times, and BIDS `acq_time` in `*_scans.tsv`).
- FIF headers have clock-derived identifiers (file and measurement IDs, processing-history dates) replaced with deterministic, time-free values.
- Any compressed output (e.g. `.fif.gz`, `.zip`, `.tar.*`) is written with zeroed or fixed timestamps and no original filename or creation time in its headers or entries.
- The tool's own metadata (conversion manifest, report, BIDS `GeneratedBy`) contains no wall-clock dates by default.
- A post-conversion audit scans the output for residual dates and fails the recording if any are found.
- **BREAKING (relative to planned `mieeg-to-bids-converter` behavior)**: the manifest and report no longer record time of conversion.

## Capabilities

### New Capabilities
- `timestamp-removal`: Guarantee that converted output contains no acquisition date or creation time in file headers, BIDS tables, or compressed-archive metadata, and that this is audited.

### Modified Capabilities
<!-- None in openspec/specs; related behavior in the unarchived `mieeg-to-bids-converter` change (manifest, validation/reporting) is adjusted in design. -->

## Impact

- Code: the convert stage of the planned `mieeg2bids` package, a post-write audit step, and the manifest/report writers.
- Dependencies: standard library (`gzip`, `zipfile`, `tarfile`); MNE/MNE-BIDS APIs for measurement-date handling.
- Behavior: relative event timing is preserved; absolute wall-clock time of the session is lost by design. Users needing the date must keep it in the (private) source data.
- Depends on `mieeg-to-bids-converter`.
