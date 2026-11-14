## Context

See proposal.md. This change covers both the regex configured path and the key-label default (formerly the separate `extract-entities-from-filename` change), with header precedence on top. What header-derived entities are available depends on each reader and is assumed small (e.g. a subject ID stored in the header); readers expose them as an optional dict.

## Goals / Non-Goals

**Goals:**
- Configuration-time failure for bad regexes; clear precedence; one shared label validator.

**Non-Goals:**
- Matching against full paths or directory names (filename only); extracting other entities (acq, proc, etc.).

## Decisions

- **`re.fullmatch`-style semantics are not imposed; `re.search` on the file name** so authors can omit anchors, but anchors are encouraged. Alternative: `fullmatch`; stricter, but surprising with extensions and suffixes.
- **Default parser: split the stem on `_`, match each token against `^(sub|ses|task|run)-([A-Za-z0-9]+)$`**, ignoring other tokens, after stripping all suffixes (`.fif.gz`, `.ds`, `.vhdr`). Case variants such as `Sub-01` do not match and are reported as missing rather than normalized. Alternative: one big regex; order-dependent.
- **Group names equal BIDS entity labels spelled out** (`subject`, `session`, `task`, `run`) in config, mapped internally to `sub`, `ses`, `task`, `run`. The earlier short names are not accepted, to keep one spelling.
- **Validation at load time** with `re.compile` and `pattern.groupindex`; examples run at load too.
- **Resolution order**: header-derived → regex → key-label fallback (only when the rule has no regex). Disagreement between header and regex is an error, never silently preferred.
- **Reader contract**: readers may return `header_entities: dict[str, str]`; empty by default.

## Risks / Trade-offs

- [Reader header values unreliable (placeholder subject IDs like "anonymous")] → conflict check surfaces it; a per-rule option `ignore_header: [subject]` is deferred unless needed.
- [Search semantics match unintended substrings] → examples and dry-run; documentation recommends anchors.
- [Real filenames may not use key-label style] → regex configuration; confirm with samples during implementation.
- [Hyphenated labels like `sub-01-b` are illegal in BIDS] → rejected with a clear message.

## Open Questions

- Which entities should the Cerca and other readers actually expose from headers? Decided per reader during implementation; it does not alter this change's behavior.
