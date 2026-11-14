"""Mapping configuration: how source files map to BIDS entities."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

ENTITIES = ("sub", "ses", "task", "run")
DATATYPES = ("eeg", "meg", "ieeg")
_TEMPLATE_GROUP = re.compile(r"\{(\w+)\}")


class ConfigError(Exception):
    """Raised when the configuration file is invalid."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DatasetInfo(_Model):
    name: str = "Converted dataset"
    authors: list[str] = Field(default_factory=list)
    license: str | None = None
    bids_version: str | None = None


class Rule(_Model):
    """Maps source files whose relative path matches ``pattern`` to BIDS entities.

    ``pattern`` is a regular expression (``re.search``) applied to the POSIX path of the file
    relative to the source directory. ``entities`` values are literals or templates referring
    to named groups, e.g. ``"{subject}"``.
    """

    name: str
    pattern: str
    datatype: str
    entities: dict[str, str]
    reader: str | None = None
    reader_options: dict[str, Any] = Field(default_factory=dict)

    @field_validator("datatype")
    @classmethod
    def _datatype(cls, v: str) -> str:
        if v not in DATATYPES:
            raise ValueError(f"datatype must be one of {DATATYPES}, got {v!r}")
        return v

    @field_validator("entities")
    @classmethod
    def _entities(cls, v: dict[str, str]) -> dict[str, str]:
        unknown = set(v) - set(ENTITIES)
        if unknown:
            raise ValueError(f"unknown entities {sorted(unknown)}; allowed: {list(ENTITIES)}")
        for required in ("sub", "task"):
            if required not in v:
                raise ValueError(f"entity {required!r} is required")
        return v

    def compiled(self) -> re.Pattern[str]:
        return re.compile(self.pattern)


class Config(_Model):
    dataset: DatasetInfo = Field(default_factory=DatasetInfo)
    rules: list[Rule]
    participants: dict[str, dict[str, Any]] = Field(default_factory=dict)
    event_names: dict[str, int] = Field(default_factory=dict)

    def validate_patterns(self) -> None:
        for rule in self.rules:
            try:
                compiled = rule.compiled()
            except re.error as exc:
                raise ConfigError(f"rule {rule.name!r}: invalid regex: {exc}") from exc
            for ent, value in rule.entities.items():
                for group in _TEMPLATE_GROUP.findall(value):
                    if group not in compiled.groupindex:
                        raise ConfigError(
                            f"rule {rule.name!r}: entity {ent!r} refers to group "
                            f"{group!r} which the pattern does not define"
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
    config.validate_patterns()
    return config


def _format_validation_error(exc: ValidationError) -> str:
    lines = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"])
        lines.append(f"{loc}: {err['msg']}")
    return "invalid configuration: " + "; ".join(lines)
