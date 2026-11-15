from __future__ import annotations

import mne
import numpy as np
import pytest

mne.set_log_level("ERROR")


def make_raw(kind: str, n_ch: int = 4, sfreq: float = 100.0, secs: int = 5, events: bool = True):
    rng = np.random.default_rng(0)
    names = [f"{kind.upper()}{i}" for i in range(n_ch)]
    ch_type = {"eeg": "eeg", "ieeg": "seeg", "meg": "mag"}[kind]
    info = mne.create_info(names, sfreq, ch_type)
    raw = mne.io.RawArray(rng.standard_normal((n_ch, int(sfreq * secs))) * 1e-6, info)
    if events:
        raw.set_annotations(mne.Annotations([1.0, 2.0], [0.1, 0.1], ["stim", "resp"]))
    return raw


@pytest.fixture
def source(tmp_path):
    """A minimally structured source tree with EEG, iEEG and MEG recordings."""
    src = tmp_path / "source"
    (src / "eeg").mkdir(parents=True)
    (src / "ieeg").mkdir()
    (src / "meg").mkdir()
    make_raw("eeg").save(src / "eeg" / "S01_rest_raw.fif")
    make_raw("eeg").save(src / "eeg" / "S02_rest_raw.fif")
    make_raw("ieeg").save(src / "ieeg" / "S01_rest_raw.fif")
    make_raw("meg").save(src / "meg" / "S01_rest_raw.fif")
    return src


CONFIG_YAML = """
dataset:
  name: Test dataset
  authors: [A. Author]
  license: CC0
rules:
  - name: eeg
    regex: '^eeg/S(?P<subject>\\d+)_(?P<task>[a-z]+)_raw\\.fif$'
    datatype: eeg
  - name: ieeg
    regex: '^ieeg/S(?P<subject>\\d+)_(?P<task>[a-z]+)_raw\\.fif$'
    datatype: ieeg
  - name: meg
    regex: '^meg/S(?P<subject>\\d+)_(?P<task>[a-z]+)_raw\\.fif$'
    datatype: meg
participants:
  "01": {age: 30, sex: F}
event_names: {stim: 1, resp: 2}
"""


@pytest.fixture
def config_path(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(CONFIG_YAML)
    return path


def pytest_addoption(parser):
    parser.addoption(
        "--large-datasets", action="store_true",
        help="also run tests that download large MNE datasets (e.g. somato, ~600 MB)",
    )


def pytest_collection_modifyitems(config, items):
    if config.getoption("--large-datasets"):
        return
    skip = pytest.mark.skip(reason="large dataset download: pass --large-datasets to run")
    for item in items:
        if "large_dataset" in item.keywords:
            item.add_marker(skip)
