"""Mapping configuration: how source files map to BIDS entities."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from . import entities
from .datatype import IEEG_CHOICES

DATATYPES = ("eeg", "meg", "ieeg")


class ConfigError(Exception):
    """Raised when the configuration file is invalid."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DatasetInfo(_Model):
    name: str | None = None
    authors: list[str] = Field(default_factory=list)
    license: str | None = None
    bids_version: str | None = None


class Example(_Model):
    """A source path (relative to the source directory) and the entities it must yield."""

    file: str
    entities: dict[str, Any]


class Rule(_Model):
    """Maps source recordings to BIDS entities.

    ``regex`` is searched in the file's POSIX path relative to the source directory; it both
    selects the files of the rule and, through its named groups ``subject``, ``task`` and
    optionally ``session`` and ``run``, extracts the entities. A rule without ``regex`` selects
    every recording and reads ``sub-``/``ses-``/``task-``/``run-`` tokens from the filename.
    """

    name: str
    datatype: str | None = None
    ieeg_type: str | None = None
    regex: str | None = None
    examples: list[Example] = Field(default_factory=list)
    reader: str | None = None
    reader_options: dict[str, Any] = Field(default_factory=dict)

    @field_validator("datatype")
    @classmethod
    def _datatype(cls, v: str | None) -> str | None:
        if v is not None and v not in DATATYPES:
            raise ValueError(f"datatype must be one of {DATATYPES}, got {v!r}")
        return v

    @field_validator("ieeg_type")
    @classmethod
    def _ieeg_type(cls, v: str | None) -> str | None:
        if v is not None and v not in IEEG_CHOICES:
            raise ValueError(f"ieeg_type must be one of {IEEG_CHOICES}, got {v!r}")
        return v

    def compiled(self) -> re.Pattern[str] | None:
        return re.compile(self.regex) if self.regex is not None else None

    def extract(self, rel_path: str) -> entities.Extraction | None:
        """Entities from the filename side; ``None`` if the regex does not match."""
        pattern = self.compiled()
        if pattern is None:
            return entities.from_key_labels(rel_path.rsplit("/", 1)[-1])
        return entities.from_regex(pattern, rel_path)


class Config(_Model):
    dataset: DatasetInfo = Field(default_factory=DatasetInfo)
    rules: list[Rule] = Field(default_factory=list)
    participants: dict[str, dict[str, Any]] = Field(default_factory=dict)
    event_names: dict[str, int] = Field(default_factory=dict)

    def with_options(
        self, *, regex: str | None = None, datatype: str | None = None, ieeg_type: str | None = None
    ) -> Config:
        """Apply command-line options: ``regex`` replaces the rules; no rules means key-labels."""
        rules = list(self.rules)
        if regex is not None:
            rules = [Rule(name="cli-regex", datatype=datatype, regex=regex)]
        elif not rules:
            rules = [Rule(name="key-labels", datatype=datatype)]
        if datatype is not None:
            rules = [r.model_copy(update={"datatype": datatype}) for r in rules]
        if ieeg_type is not None:
            rules = [r.model_copy(update={"ieeg_type": ieeg_type}) for r in rules]
        config = self.model_copy(update={"rules": rules})
        config.validate_rules()
        return config

    def validate_rules(self) -> None:
        for rule in self.rules:
            if rule.regex is not None:
                self._validate_regex(rule)
            for example in rule.examples:
                self._validate_example(rule, example)

    @staticmethod
    def _validate_regex(rule: Rule) -> None:
        try:
            pattern = rule.compiled()
        except re.error as exc:
            raise ConfigError(f"rule {rule.name!r}: invalid regex: {exc}") from exc
        groups = set(pattern.groupindex)
        unknown = groups - set(entities.GROUP_NAMES)
        if unknown:
            raise ConfigError(
                f"rule {rule.name!r}: unknown capture group(s) {sorted(unknown)}; "
                f"allowed: {sorted(entities.GROUP_NAMES)}"
            )
        for required in ("subject", "task"):
            if required not in groups:
                raise ConfigError(f"rule {rule.name!r}: regex lacks the {required!r} group")

    @staticmethod
    def _validate_example(rule: Rule, example: Example) -> None:
        expected = {}
        for key, value in example.entities.items():
            ent = entities.GROUP_NAMES.get(key)
            if ent is None:
                raise ConfigError(
                    f"rule {rule.name!r}: example {example.file!r} has unknown entity {key!r}"
                )
            expected[ent] = str(value)
        got = rule.extract(example.file)
        actual = (
            None if got is None
            else entities.require(entities.Extraction(dict(got.entities), list(got.errors)))
        )
        if actual is None or actual.errors or actual.entities != expected:
            shown = "no match" if actual is None else (
                f"{actual.entities}" + (f" errors={[m for _, m in actual.errors]}" if actual.errors else "")
            )
            raise ConfigError(
                f"rule {rule.name!r}: example {example.file!r} expected {expected} but got {shown}"
            )


def load_config(path: str | Path) -> Config:
    """Load and validate a YAML mapping configuration."""
    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read configuration {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"configuration {path} must be a mapping")
    try:
        config = Config.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(_format_validation_error(exc)) from exc
    config.validate_rules()
    return config


def _format_validation_error(exc: ValidationError) -> str:
    lines = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"])
        lines.append(f"{loc}: {err['msg']}")
    return "invalid configuration: " + "; ".join(lines)
