"""Extraction and validation of the BIDS entities ``sub``, ``ses``, ``task`` and ``run``.

Entities come from three places, in order of precedence: the recording's file header (when the
reader exposes it), a per-rule regular expression with named groups, or, for rules without a
regex, ``key-label`` tokens in the filename (``sub-01_ses-02_task-rest_run-3``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

ENTITIES = ("sub", "ses", "task", "run")
REQUIRED = ("sub", "task")
# Names users write in the regex's capture groups, mapped to the internal entity keys.
GROUP_NAMES = {"subject": "sub", "session": "ses", "task": "task", "run": "run"}

RECORDING_EXTENSIONS = (
    ".fif.gz", ".fif", ".edf", ".bdf", ".vhdr", ".set", ".cnt", ".ds", ".sqd", ".con", ".cmeg",
)

_LABEL = re.compile(r"[A-Za-z0-9]+")
_KEY_TOKEN = re.compile(r"^(sub|ses|task|run)-(.*)$")


@dataclass
class Extraction:
    entities: dict[str, str] = field(default_factory=dict)
    # (status, message) with status in {"invalid", "ambiguous", "conflict"}
    errors: list[tuple[str, str]] = field(default_factory=list)


def check_label(entity: str, value: str) -> str | None:
    """Return an error message if ``value`` is not a valid label for ``entity``."""
    if entity == "run":
        return None if value.isdigit() else f"invalid run label {value!r}: must be digits"
    if not _LABEL.fullmatch(value):
        return f"invalid {entity} label {value!r}: must be alphanumeric"
    return None


def strip_recording_extension(name: str) -> str:
    lower = name.lower()
    for ext in RECORDING_EXTENSIONS:
        if lower.endswith(ext):
            return name[: -len(ext)]
    return name.rsplit(".", 1)[0] if "." in name else name


def from_key_labels(filename: str) -> Extraction:
    """Extract entities from ``key-label`` tokens of the filename, in any order."""
    found: dict[str, list[str]] = {}
    for token in strip_recording_extension(filename).split("_"):
        m = _KEY_TOKEN.match(token)
        if m:
            found.setdefault(m.group(1), []).append(m.group(2))
    result = Extraction()
    for ent, values in found.items():
        if len(set(values)) > 1:
            result.errors.append(("ambiguous", f"conflicting {ent} values: {', '.join(values)}"))
            continue
        error = check_label(ent, values[0])
        if error:
            result.errors.append(("invalid", error))
        else:
            result.entities[ent] = values[0]
    return result


def from_regex(pattern: re.Pattern[str], text: str) -> Extraction | None:
    """Extract entities with the named groups of ``pattern``; ``None`` if it does not match."""
    m = pattern.search(text)
    if m is None:
        return None
    result = Extraction()
    for group, ent in GROUP_NAMES.items():
        if group not in pattern.groupindex:
            continue
        value = m.group(group)
        if not value:  # optional group that did not participate
            continue
        error = check_label(ent, value)
        if error:
            result.errors.append(("invalid", error))
        else:
            result.entities[ent] = value
    return result


def merge_header(filename_part: Extraction, header: dict[str, str]) -> Extraction:
    """Apply header values over filename-derived ones; disagreement is a conflict."""
    result = Extraction(dict(filename_part.entities), list(filename_part.errors))
    for ent, value in header.items():
        if ent not in ENTITIES:
            continue
        error = check_label(ent, value)
        if error:
            result.errors.append(("invalid", f"header {error}"))
            continue
        existing = filename_part.entities.get(ent)
        if existing is not None and existing != value:
            result.errors.append((
                "conflict", f"{ent}: header says {value!r} but the filename gives {existing!r}"
            ))
            continue
        result.entities[ent] = value
    return result


def require(result: Extraction) -> Extraction:
    for ent in REQUIRED:
        if ent not in result.entities and not any(ent in m for _, m in result.errors):
            result.errors.append((
                "invalid", f"required entity {ent!r} not found in the header or the filename"
            ))
    return result
