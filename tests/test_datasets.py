"""End-to-end conversions of real example files fetched with ``mne.datasets``.

These are the datasets used in the MNE-BIDS documentation. They are cached by MNE (``MNE_DATA``
or ``~/mne_data``); a failed download skips the test. Deselect all of them with
``-m "not datasets"``; the large somato MEG download needs ``--large-datasets``.
"""

import hashlib
import warnings
from collections import Counter

import mne
import pytest

from mieeg2bids.cli import main

pytestmark = pytest.mark.datasets


def fetch(download, *args, **kwargs):
    """Run an ``mne.datasets`` downloader; skip the test if the download is impossible."""
    try:
        return download(*args, update_path=False, verbose="error", **kwargs)
    except Exception as exc:  # noqa: BLE001 - offline, server down, disk full...
        pytest.skip(f"cannot download MNE dataset: {type(exc).__name__}: {exc}")


@pytest.fixture(scope="session")
def eegbci_edf():
    """Subject 1, run 3 of the EEG Motor Movement/Imagery dataset: a real 64-channel EDF."""
    (path,) = fetch(mne.datasets.eegbci.load_data, 1, runs=[3])
    return path


@pytest.fixture(scope="session")
def misc_data():
    from pathlib import Path

    return Path(fetch(mne.datasets.misc.data_path))


@pytest.fixture(scope="session")
def somato_fif():
    from pathlib import Path

    root = Path(fetch(mne.datasets.somato.data_path))
    return root / "sub-01" / "meg" / "sub-01_task-somato_meg.fif"


def link(target, folder, name):
    """Expose a downloaded file under a source-style name, without copying or touching it."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.symlink_to(target)
    return path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(src, out, *extra):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return main(["convert", str(src), str(out), *extra])


EEG_REGEX = r"^S(?P<subject>\d+)_(?P<task>[a-z]+)_R(?P<run>\d+)\.edf$"


def test_eegbci_edf_to_bids(eegbci_edf, tmp_path, capsys):
    src = tmp_path / "src"
    source = link(eegbci_edf, src, "S001_motor_R03.edf")
    before = sha(eegbci_edf)
    out = tmp_path / "bids"
    assert run(src, out, "--regex", EEG_REGEX) == 0
    eeg = out / "sub-001/eeg"
    assert (eeg / "sub-001_task-motor_run-03_eeg.edf").exists()
    for suffix in ("eeg.json", "channels.tsv", "events.tsv"):
        assert (eeg / f"sub-001_task-motor_run-03_{suffix}").exists(), suffix
    channels = (eeg / "sub-001_task-motor_run-03_channels.tsv").read_text().splitlines()
    assert len(channels) == 1 + 64
    events = (eeg / "sub-001_task-motor_run-03_events.tsv").read_text().splitlines()
    assert len(events) == 1 + 30  # each of the 30 annotations exactly once
    assert Counter(line.split("\t")[2] for line in events[1:]) == Counter(T0=15, T1=8, T2=7)
    assert sha(eegbci_edf) == before and source.is_symlink()  # source untouched
    for name in ("dataset_description.json", "README", "CHANGES", "participants.json"):
        assert (out / name).exists()
    assert "Placeholders to complete" in capsys.readouterr().out


def test_eegbci_dry_run_infers_eeg(eegbci_edf, tmp_path, capsys):
    src = tmp_path / "src"
    link(eegbci_edf, src, "S001_motor_R03.edf")
    assert run(src, tmp_path / "bids", "--regex", EEG_REGEX, "--dry-run") == 0
    assert "sub-001/eeg/sub-001_task-motor_run-03_eeg" in capsys.readouterr().out
    assert not (tmp_path / "bids").exists()


def test_eegbci_rerun_skips_unchanged(eegbci_edf, tmp_path, capsys):
    src = tmp_path / "src"
    link(eegbci_edf, src, "S001_motor_R03.edf")
    out = tmp_path / "bids"
    assert run(src, out, "--regex", EEG_REGEX) == 0
    capsys.readouterr()
    assert run(src, out, "--regex", EEG_REGEX) == 0
    assert "skipped" in capsys.readouterr().out


@pytest.mark.xfail(
    strict=True,
    reason="timestamp removal is not implemented yet (change strip-timestamps-from-output)",
)
def test_eegbci_acquisition_date_not_in_output(eegbci_edf, tmp_path):
    """Real recording dated 2009-08-12: the date must not reach the BIDS dataset."""
    src = tmp_path / "src"
    link(eegbci_edf, src, "S001_motor_R03.edf")
    out = tmp_path / "bids"
    assert run(src, out, "--regex", EEG_REGEX) == 0
    scans = next(out.rglob("*_scans.tsv")).read_text()
    assert "2009" not in scans


@pytest.mark.xfail(
    strict=True,
    reason="iEEG files with electrode positions in the CapTrak (head) frame are rejected by "
    "MNE-BIDS ('space (CapTrak) is not valid for datatype ieeg'); handling is undecided",
)
@pytest.mark.parametrize(
    ("relpath", "task", "channel_types"),
    [
        ("ecog/sample_ecog_ieeg.fif", "ecog", {"ECOG": 320, "SEEG": 74}),
        ("seeg/sample_seeg_ieeg.fif", "seeg", {"SEEG": 119}),
    ],
)
def test_ieeg_misc_dataset_to_bids(misc_data, tmp_path, relpath, task, channel_types):
    src = tmp_path / "src"
    link(misc_data / relpath, src, f"S01_{task}_raw.fif")
    out = tmp_path / "bids"
    regex = r"^S(?P<subject>\d+)_(?P<task>[a-z]+)_raw\.fif$"
    assert run(src, out, "--regex", regex) == 0  # datatype inferred, no --datatype
    ieeg = out / "sub-01/ieeg"
    assert (ieeg / f"sub-01_task-{task}_ieeg.vhdr").exists()
    assert (ieeg / f"sub-01_task-{task}_ieeg.json").exists()
    rows = (ieeg / f"sub-01_task-{task}_channels.tsv").read_text().splitlines()
    header = rows[0].split("\t")
    types = Counter(r.split("\t")[header.index("type")] for r in rows[1:])
    assert {k: v for k, v in types.items() if k in channel_types} == channel_types


@pytest.mark.large_dataset
def test_somato_meg_to_bids(somato_fif, tmp_path):
    """MEG example of the MNE-BIDS docs (Elekta/Neuromag FIF, ~600 MB download)."""
    src = tmp_path / "src"
    link(somato_fif, src, "S01_somato_raw.fif")
    out = tmp_path / "bids"
    regex = r"^S(?P<subject>\d+)_(?P<task>[a-z]+)_raw\.fif$"
    assert run(src, out, "--regex", regex) == 0  # datatype inferred as meg
    meg = out / "sub-01/meg"
    assert (meg / "sub-01_task-somato_meg.fif").exists()
    for suffix in ("meg.json", "channels.tsv"):
        assert (meg / f"sub-01_task-somato_{suffix}").exists(), suffix
    assert (meg / "sub-01_coordsystem.json").exists()


@pytest.mark.large_dataset
@pytest.mark.xfail(
    strict=True,
    reason="events are only taken from raw annotations; triggers on a stim channel "
    "(as in this file) are not extracted yet",
)
def test_somato_stim_channel_events_written(somato_fif, tmp_path):
    src = tmp_path / "src"
    link(somato_fif, src, "S01_somato_raw.fif")
    out = tmp_path / "bids"
    regex = r"^S(?P<subject>\d+)_(?P<task>[a-z]+)_raw\.fif$"
    assert run(src, out, "--regex", regex) == 0
    assert (out / "sub-01/meg/sub-01_task-somato_events.tsv").exists()
