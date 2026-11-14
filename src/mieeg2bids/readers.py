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
