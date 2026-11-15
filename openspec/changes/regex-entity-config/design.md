## Context

See proposal.md. This change covers both the regex configured path and the key-label default (formerly the separate `extract-entities-from-filename` change), with header precedence on top. What header-derived entities are available depends on each reader and is assumed small (e.g. a subject ID stored in the header); readers expose them as an optional dict.

## Goals / Non-Goals

**Goals:**
- Configuration-time failure for bad regexes; clear precedence; one shared label validator.

**Non-Goals:**
- Extracting other entities (acq, proc, etc.); fixed literal entity values (all entities come from the header or the regex/key-label extraction); the key-label default does not read directories.

## Decisions

- **The regex is the single entity configuration and is searched (`re.search`) in the path relative to the source directory**, replacing the earlier `pattern` plus `{group}` `entities` templates. It selects the rule's files and maps captured groups to entities; the relative path (not the bare filename) is used because the regex is also the only way to separate datatypes that live in different folders with identical filenames. Anchors are encouraged but not required. Alternative: `fullmatch`; stricter, but surprising with extensions and suffixes.
- **Default parser: split the stem on `_`, match each token against `^(sub|ses|task|run)-([A-Za-z0-9]+)$`**, ignoring other tokens, after stripping all suffixes (`.fif.gz`, `.ds`, `.vhdr`). Case variants such as `Sub-01` do not match and are reported as missing rather than normalized. Alternative: one big regex; order-dependent.
- **Group names equal BIDS entity labels spelled out** (`subject`, `session`, `task`, `run`) in config, mapped internally to `sub`, `ses`, `task`, `run`. The earlier short names are not accepted, to keep one spelling.
- **Validation at load time** with `re.compile` and `pattern.groupindex`; examples run at load too.
- **Resolution order**: header-derived → regex → key-label fallback (only when the rule has no regex). Disagreement between header and regex is an error, never silently preferred.
- **Reader contract**: a registry of optional `header_entities` functions (`register_header_entities`), keyed like readers, returning `sub`/`ses`/`task`/`run`; absent for all built-in readers, so the precedence logic is exercised with stub readers until a real one exposes header entities.
- **A rule without `regex` selects every recording** and uses key-label extraction, so ambiguity is reported when several such rules exist or when they overlap a regex rule.

- **Path building by MNE-BIDS `BIDSPath`; label validation stays stricter.** `BIDSPath` builds names and folders and rejects `-`, `_`, `/` and non-numeric runs, but accepts characters such as `.` that BIDS labels forbid, so the alphanumeric/digit check remains in this tool and `BIDSPath` is used only for path construction. Alternative: rely on `BIDSPath` alone; rejected as too permissive.

## Risks / Trade-offs

- [Reader header values unreliable (placeholder subject IDs like "anonymous")] → conflict check surfaces it; a per-rule option `ignore_header: [subject]` is deferred unless needed.
- [Search semantics match unintended substrings] → examples and dry-run; documentation recommends anchors.
- [Real filenames may not use key-label style] → regex configuration; confirm with samples during implementation.
- [Hyphenated labels like `sub-01-b` are illegal in BIDS] → rejected with a clear message.

## Open Questions

- Which entities should the Cerca and other readers actually expose from headers? Decided per reader during implementation; it does not alter this change's behavior.
