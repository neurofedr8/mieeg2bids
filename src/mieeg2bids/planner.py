"""Discover source recordings and plan their BIDS targets."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .config import ENTITIES, Config, Rule

# Primary files of recording formats we recognise. Multi-file formats (BrainVision, FIF splits)
# are represented by their header/first file only.
RECORDING_EXTENSIONS = (
    ".fif.gz", ".fif", ".edf", ".bdf", ".vhdr", ".set", ".cnt", ".ds", ".sqd", ".con", ".cmeg",
)
_BIDS_LABEL = re.compile(r"[A-Za-z0-9]+")
_TEMPLATE = re.compile(r"\{(\w+)\}")


def is_recording(path: Path) -> bool:
    return path.name.lower().endswith(RECORDING_EXTENSIONS)


def discover(source: Path) -> list[Path]:
    """Return sorted recording paths under ``source``. ``*.ds`` directories count as one file."""
    found: list[Path] = []

    def walk(directory: Path) -> None:
        for child in sorted(directory.iterdir()):
            if child.name.startswith("."):
                continue
            if child.is_dir():
                if child.name.lower().endswith(".ds"):
                    found.append(child)
                else:
                    walk(child)
            elif is_recording(child):
                found.append(child)

    walk(source)
    return found


@dataclass
class PlanItem:
    source: Path
    rel: str
    rule: str | None = None
    datatype: str | None = None
    entities: dict[str, str] = field(default_factory=dict)
    reader: str | None = None
    reader_options: dict = field(default_factory=dict)
    bids_rel: str | None = None  # planned relative path (without extension)
    problems: list[str] = field(default_factory=list)
    status: str = "planned"  # planned | unmapped | ambiguous | invalid | collision

    @property
    def ok(self) -> bool:
        return self.status == "planned" and not self.problems


def bids_basename(entities: dict[str, str], datatype: str) -> tuple[str, str]:
    """Return (directory, filename stem) relative to the dataset root."""
    parts = [f"sub-{entities['sub']}"]
    folder = Path(f"sub-{entities['sub']}")
    if "ses" in entities:
        parts.append(f"ses-{entities['ses']}")
        folder /= f"ses-{entities['ses']}"
    parts.append(f"task-{entities['task']}")
    if "run" in entities:
        parts.append(f"run-{entities['run']}")
    parts.append(datatype)
    return (folder / datatype).as_posix(), "_".join(parts)


def _render(rule: Rule, match: re.Match[str]) -> tuple[dict[str, str], list[str]]:
    entities: dict[str, str] = {}
    problems: list[str] = []
    for ent in ENTITIES:
        template = rule.entities.get(ent)
        if template is None:
            continue
        value = _TEMPLATE.sub(lambda m: match.group(m.group(1)) or "", template)
        if value == "":
            if ent in ("sub", "task"):
                problems.append(f"required entity {ent!r} is empty")
            continue  # optional entity not captured
        if ent == "run":
            if not value.isdigit():
                problems.append(f"invalid run label {value!r}: must be digits")
                continue
        elif not _BIDS_LABEL.fullmatch(value):
            problems.append(f"invalid {ent} label {value!r}: must be alphanumeric")
            continue
        entities[ent] = value
    return entities, problems


def make_plan(source: Path, config: Config) -> list[PlanItem]:
    compiled = [(rule, rule.compiled()) for rule in config.rules]
    items: list[PlanItem] = []
    for path in discover(source):
        rel = path.relative_to(source).as_posix()
        item = PlanItem(source=path, rel=rel)
        matches = [(r, m) for r, p in compiled if (m := p.search(rel))]
        if not matches:
            item.status = "unmapped"
            item.problems.append("matches no mapping rule")
        elif len(matches) > 1:
            item.status = "ambiguous"
            names = ", ".join(r.name for r, _ in matches)
            item.problems.append(f"matches several rules: {names}")
        else:
            rule, match = matches[0]
            item.rule, item.datatype, item.reader = rule.name, rule.datatype, rule.reader
            item.reader_options = rule.reader_options
            item.entities, problems = _render(rule, match)
            if problems:
                item.status = "invalid"
                item.problems.extend(problems)
            else:
                folder, stem = bids_basename(item.entities, rule.datatype)
                item.bids_rel = f"{folder}/{stem}"
        items.append(item)

    by_target: dict[str, list[PlanItem]] = defaultdict(list)
    for item in items:
        if item.bids_rel:
            by_target[item.bids_rel].append(item)
    for target, group in by_target.items():
        if len(group) > 1:
            others = ", ".join(i.rel for i in group)
            for item in group:
                item.status = "collision"
                item.problems.append(f"maps to {target} together with: {others}")
    return items
