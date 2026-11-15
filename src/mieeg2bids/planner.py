"""Discover source recordings and plan their BIDS targets."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from mne_bids import BIDSPath

from . import datatype, entities
from .config import Config, Rule
from .entities import RECORDING_EXTENSIONS
from .readers import ReaderError, channel_types, datatype_hint, read_header_entities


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
    retype: str | None = None  # channel type given to ``eeg`` channels (iEEG override)
    notes: list[str] = field(default_factory=list)
    bids_rel: str | None = None  # planned relative path (without extension)
    problems: list[str] = field(default_factory=list)
    status: str = "planned"  # planned | unmapped | ambiguous | invalid | collision

    @property
    def ok(self) -> bool:
        return self.status == "planned" and not self.problems


def bids_basename(entities: dict[str, str], datatype: str) -> tuple[str, str]:
    """Return (directory, filename stem) relative to the dataset root, built by MNE-BIDS."""
    path = BIDSPath(
        subject=entities["sub"], session=entities.get("ses"), task=entities["task"],
        run=entities.get("run"), datatype=datatype, suffix=datatype,
    )
    return path.directory.as_posix(), path.basename


_STATUS_ORDER = ("ambiguous", "conflict", "invalid")


def _decide_datatype(item: PlanItem, rule: Rule) -> bool:
    """Set the item's datatype from the rule, a hint or the channels; False on failure."""
    if rule.datatype is None:
        hint = datatype_hint(item.source, rule.reader)
        if hint is not None:
            item.datatype = hint
            return True
    try:
        types = channel_types(item.source, rule.reader, rule.reader_options)
        decision = datatype.resolve(rule.datatype, types, rule.ieeg_type)
    except (ReaderError, datatype.DatatypeError) as exc:
        item.status = "invalid"
        item.problems.append(str(exc))
        return False
    item.datatype, item.retype = decision.datatype, decision.retype
    if decision.note:
        item.notes.append(decision.note)
    return True


def _resolve(item: PlanItem, rule: Rule, extraction: entities.Extraction) -> None:
    """Merge header entities, enforce required ones, decide the datatype, build the path."""
    try:
        header = read_header_entities(item.source, rule.reader, rule.reader_options)
    except ReaderError as exc:
        extraction.errors.append(("invalid", str(exc)))
        header = {}
    result = entities.require(entities.merge_header(extraction, header))
    if result.errors:
        codes = {code for code, _ in result.errors}
        item.status = next(c for c in _STATUS_ORDER if c in codes)
        item.problems.extend(message for _, message in result.errors)
        return
    item.entities = result.entities
    if not _decide_datatype(item, rule):
        return
    folder, stem = bids_basename(item.entities, item.datatype)
    item.bids_rel = f"{folder}/{stem}"


def make_plan(source: Path, config: Config) -> list[PlanItem]:
    items: list[PlanItem] = []
    for path in discover(source):
        rel = path.relative_to(source).as_posix()
        item = PlanItem(source=path, rel=rel)
        candidates = [(rule, ext) for rule in config.rules if (ext := rule.extract(rel)) is not None]
        if not candidates:
            item.status = "unmapped"
            item.problems.append("matches no mapping rule")
        elif len(candidates) > 1:
            item.status = "ambiguous"
            names = ", ".join(r.name for r, _ in candidates)
            item.problems.append(f"matches several rules: {names}")
        else:
            rule, extraction = candidates[0]
            item.rule = rule.name
            item.reader, item.reader_options = rule.reader, rule.reader_options
            _resolve(item, rule, extraction)
        items.append(item)

    by_target: dict[str, list[PlanItem]] = defaultdict(list)
    for item in items:
        if item.bids_rel and item.status == "planned":
            by_target[item.bids_rel].append(item)
    for target, group in by_target.items():
        if len(group) > 1:
            others = ", ".join(i.rel for i in group)
            for item in group:
                item.status = "collision"
                item.problems.append(f"maps to {target} together with: {others}")
    return items
