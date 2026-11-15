import mne
import numpy as np
import pytest
from mne_bids.utils import _handle_datatype

from mieeg2bids.datatype import DatatypeError, infer, resolve

KINDS = ["mag", "grad", "eeg", "seeg", "ecog", "dbs"]


def raw_with(*types):
    info = mne.create_info([f"c{i}" for i in range(len(types))], 100.0, list(types))
    return mne.io.RawArray(np.zeros((len(types), 50)), info, verbose="error")


@pytest.mark.parametrize(
    ("types", "expected"),
    [
        ({"mag"}, "meg"),
        ({"mag", "eeg"}, "meg"),
        ({"grad", "mag", "eeg", "stim"}, "meg"),
        ({"seeg"}, "ieeg"),
        ({"ecog", "eeg"}, "ieeg"),
        ({"eeg", "eog", "stim"}, "eeg"),
    ],
)
def test_infer(types, expected):
    assert infer(types) == expected


@pytest.mark.parametrize("types", [{"mag", "seeg"}, {"stim", "misc"}, set()])
def test_infer_ambiguous_or_unknown(types):
    with pytest.raises(DatatypeError, match="--datatype|specify"):
        infer(types)


@pytest.mark.parametrize(
    "types",
    [("mag",), ("mag", "eeg"), ("seeg",), ("ecog", "eeg"), ("eeg",), ("eeg", "dbs"), ("mag", "seeg")],
)
def test_matches_mne_bids(types):
    """Our rule must agree with MNE-BIDS wherever MNE-BIDS gives an answer."""
    raw = raw_with(*types)
    try:
        theirs = _handle_datatype(raw, None)
    except ValueError:
        with pytest.raises(DatatypeError):
            infer(set(types))
    else:
        assert infer(set(types)) == theirs


def test_override_meg_needs_meg_channels():
    assert resolve("meg", {"mag"}).datatype == "meg"
    with pytest.raises(DatatypeError, match="no MEG channels"):
        resolve("meg", {"eeg"})


def test_override_eeg_stored_as_meg_when_meg_channels_present():
    decision = resolve("eeg", {"mag", "eeg"})
    assert decision.datatype == "meg" and "stored as meg" in decision.note


def test_override_ieeg_with_eeg_channels_needs_ieeg_type():
    with pytest.raises(DatatypeError, match="--ieeg-type"):
        resolve("ieeg", {"eeg"})
    decision = resolve("ieeg", {"eeg"}, "seeg")
    assert (decision.datatype, decision.retype) == ("ieeg", "seeg")
    assert resolve("ieeg", {"ecog"}).retype is None


def test_override_eeg_needs_eeg_channels():
    with pytest.raises(DatatypeError, match="no EEG channels"):
        resolve("eeg", {"seeg"})
