"""Reader registry: maps a source file to an ``mne.io.Raw``."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import mne

Reader = Callable[..., "mne.io.BaseRaw"]


class ReaderError(Exception):
    """The file cannot be read."""


_REGISTRY: dict[str, Reader] = {}


def register_reader(key: str, reader: Reader) -> None:
    """Register ``reader`` under a file extension (e.g. ``.cmeg``) or an explicit reader name."""
    _REGISTRY[key.lower()] = reader


HeaderEntities = Callable[..., dict[str, str]]
_HEADER_REGISTRY: dict[str, HeaderEntities] = {}


def register_header_entities(key: str, func: HeaderEntities) -> None:
    """Register a function returning BIDS entities stored in a file's header.

    ``func(path, **options)`` returns a dict with any of ``sub``, ``ses``, ``task``, ``run``.
    Keyed like readers: by file extension or explicit reader name. Readers that expose no
    header entities need not register anything.
    """
    _HEADER_REGISTRY[key.lower()] = func


def read_header_entities(
    path: Path, reader: str | None = None, options: dict | None = None
) -> dict[str, str]:
    """Entities from the file header, or ``{}`` when none are available for this reader."""
    if reader is not None:
        func = _HEADER_REGISTRY.get(reader.lower())
    else:
        name = path.name.lower()
        func = next((f for ext, f in _HEADER_REGISTRY.items() if name.endswith(ext)), None)
    if func is None:
        return {}
    try:
        return {k: str(v) for k, v in func(path, **(options or {})).items()}
    except Exception as exc:
        raise ReaderError(f"cannot read header of {path.name}: {exc}") from exc


_DATATYPE_HINTS: dict[str, str] = {}


def register_datatype_hint(key: str, datatype: str) -> None:
    """Declare that files with this extension / reader name always have this datatype."""
    _DATATYPE_HINTS[key.lower()] = datatype


def datatype_hint(path: Path, reader: str | None = None) -> str | None:
    _ensure_builtin()
    if reader is not None:
        return _DATATYPE_HINTS.get(reader.lower())
    name = path.name.lower()
    return next((dt for ext, dt in _DATATYPE_HINTS.items() if name.endswith(ext)), None)


def channel_types(path: Path, reader: str | None = None, options: dict | None = None) -> set[str]:
    """Channel types of a recording (header-only read where the format allows it)."""
    return set(read_recording(path, reader, options).get_channel_types())


def default_reader(path: Path, **_options) -> mne.io.BaseRaw:
    return mne.io.read_raw(path, preload=False, verbose="error")


def read_recording(
    path: Path, reader: str | None = None, options: dict | None = None
) -> mne.io.BaseRaw:
    """Read ``path`` with the explicitly named reader, else by extension, else MNE's default."""
    _ensure_builtin()
    func: Reader | None
    if reader is not None:
        func = _REGISTRY.get(reader.lower())
        if func is None:
            raise ReaderError(f"unknown reader {reader!r}")
    else:
        name = path.name.lower()
        func = next((f for ext, f in _REGISTRY.items() if name.endswith(ext)), default_reader)
    try:
        return func(path, **(options or {}))
    except ReaderError:
        raise
    except Exception as exc:
        raise ReaderError(f"cannot read {path.name}: {exc}") from exc


_BUILTINS_LOADED = False


def _ensure_builtin() -> None:
    """Register bundled readers lazily (they import this module for ``ReaderError``)."""
    global _BUILTINS_LOADED
    if _BUILTINS_LOADED:
        return
    _BUILTINS_LOADED = True
    from .cerca import read_cerca

    _REGISTRY.setdefault(".cmeg", read_cerca)
    _REGISTRY.setdefault("cerca", read_cerca)
    _DATATYPE_HINTS.setdefault(".cmeg", "meg")
    _DATATYPE_HINTS.setdefault("cerca", "meg")
