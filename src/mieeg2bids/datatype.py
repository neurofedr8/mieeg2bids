"""Decide the BIDS datatype (eeg, meg, ieeg) of a recording from its channel types.

Mirrors the inference rule of MNE-BIDS (``write_raw_bids`` with no datatype), restricted to the
datatypes this tool converts, so the planned path matches what is written.
"""

from __future__ import annotations

from dataclasses import dataclass

MEG_TYPES = frozenset({"mag", "grad", "planar1", "planar2"})
IEEG_TYPES = frozenset({"seeg", "ecog", "dbs"})
IEEG_CHOICES = tuple(sorted(IEEG_TYPES))


class DatatypeError(Exception):
    """The datatype cannot be determined or does not fit the recording's channels."""


@dataclass
class Decision:
    datatype: str
    retype: str | None = None  # channel type to give the ``eeg`` channels (iEEG override)
    note: str | None = None


def infer(types: set[str]) -> str:
    """Infer the datatype from channel types, as MNE-BIDS does."""
    meg, ieeg, eeg = bool(types & MEG_TYPES), bool(types & IEEG_TYPES), "eeg" in types
    if meg and ieeg:
        raise DatatypeError(
            "recording has both MEG and intracranial channels; specify --datatype"
        )
    if meg:
        return "meg"
    if ieeg:
        return "ieeg"
    if eeg:
        return "eeg"
    raise DatatypeError(
        "no MEG, EEG or intracranial channels found; specify --datatype or fix the channel types"
    )


def resolve(requested: str | None, types: set[str], ieeg_type: str | None = None) -> Decision:
    """Combine an optional requested datatype with the channel types."""
    if requested is None:
        return Decision(infer(types))
    has_meg = bool(types & MEG_TYPES)
    if requested == "meg":
        if not has_meg:
            raise DatatypeError("datatype 'meg' requested but the recording has no MEG channels")
        return Decision("meg")
    if has_meg:  # MNE-BIDS stores eeg/ieeg recordings that contain MEG channels as meg
        return Decision(
            "meg", note=f"stored as meg: it contains MEG channels (requested {requested})"
        )
    if requested == "eeg":
        if "eeg" not in types:
            raise DatatypeError("datatype 'eeg' requested but the recording has no EEG channels")
        return Decision("eeg")
    if requested == "ieeg":
        if types & IEEG_TYPES:
            return Decision("ieeg")
        if "eeg" in types:
            if ieeg_type is None:
                raise DatatypeError(
                    "datatype 'ieeg' requested but the channels are typed 'eeg'; "
                    "add --ieeg-type seeg|ecog|dbs to say what they are"
                )
            return Decision("ieeg", retype=ieeg_type, note=f"eeg channels retyped to {ieeg_type}")
        raise DatatypeError("datatype 'ieeg' requested but the recording has no suitable channels")
    raise DatatypeError(f"unknown datatype {requested!r}")
