import json
import warnings

import mne
import numpy as np
import pytest
from mne.io.constants import FIFF

from cerca_fixture import DATE, N_OPM, N_SAMPLES, SFREQ, signal_nt, write_cerca
from mieeg2bids.cerca import read_cerca, read_cmeg_blocks
from mieeg2bids.cli import main
from mieeg2bids.readers import ReaderError, read_recording


def test_block_reader_shape_and_values(tmp_path):
    cmeg = write_cerca(tmp_path)
    data = read_cmeg_blocks(cmeg)
    assert data.shape == (1 + N_OPM + 1, N_SAMPLES)
    assert np.allclose(data[1:1 + N_OPM], signal_nt() * 2.0)


def test_trailing_partial_block_ignored(tmp_path):
    cmeg = write_cerca(tmp_path)
    cmeg.write_bytes(cmeg.read_bytes() + b"\x00" * 13)
    assert read_cmeg_blocks(cmeg).shape[1] == N_SAMPLES


def test_read_cerca_channels_units_sfreq(tmp_path):
    raw = read_cerca(write_cerca(tmp_path))
    assert raw.info["sfreq"] == SFREQ
    assert raw.ch_names == ["A1X", "A2X", "A3X", "Trigger"]
    assert raw.get_channel_types() == ["mag", "mag", "mag", "stim"]
    assert "Timestamp" not in raw.ch_names
    assert raw.info["meas_date"] is None
    assert np.allclose(raw.get_data()[:N_OPM], signal_nt() * 1e-9)  # calibrated to tesla


def test_trigger_edges_become_events(tmp_path):
    raw = read_cerca(write_cerca(tmp_path))
    assert np.allclose(raw.annotations.onset, [1.0, 3.0])
    assert set(raw.annotations.description) == {"Trigger"}


def test_geometry_from_helm_config(tmp_path):
    raw = read_cerca(write_cerca(tmp_path))
    ch = raw.info["chs"][1]
    assert np.allclose(ch["loc"][:3], [0.01, 0.02, 0.09])
    assert np.allclose(ch["loc"][3:].reshape(3, 3)[:, 2], [0, 0, 1])  # z axis = orientation
    assert ch["coil_type"] == FIFF.FIFFV_COIL_QUSPIN_ZFOPM_MAG
    assert len(raw.ch_names) == 4  # the unoccupied "none" slot adds no channel


def test_missing_geometry_warns_and_proceeds(tmp_path):
    cmeg = write_cerca(tmp_path, helm=False)
    with pytest.warns(UserWarning, match="no sensor geometry"):
        raw = read_cerca(cmeg)
    assert np.isnan(raw.info["chs"][0]["loc"][:3]).all()


def test_user_layout_file(tmp_path):
    other = tmp_path / "other"
    layout = write_cerca(other, "lay") .with_name("lay_HelmConfig.tsv")
    cmeg = write_cerca(tmp_path / "rec", helm=False)
    raw = read_cerca(cmeg, layout=layout)
    assert np.allclose(raw.info["chs"][0]["loc"][:3], [0.0, 0.02, 0.09])


def test_no_calibration_warns_and_leaves_uncalibrated(tmp_path):
    with pytest.warns(UserWarning, match="not calibrated|uncalibrated"):
        raw = read_cerca(write_cerca(tmp_path, vnt=False))
    assert "mag" not in raw.get_channel_types()
    assert np.allclose(raw.get_data()[:N_OPM], signal_nt() * 2.0)


@pytest.mark.parametrize(
    ("kwargs", "missing"),
    [({"channels": False}, "_channels.tsv"), ({"meg_json": False}, "_meg.json")],
)
def test_missing_required_companion(tmp_path, kwargs, missing):
    cmeg = write_cerca(tmp_path, **kwargs)
    with pytest.raises(ReaderError, match=missing):
        read_recording(cmeg)


def test_corrupt_block_header(tmp_path):
    with pytest.raises(ReaderError, match="magic number mismatch in block 3"):
        read_cerca(write_cerca(tmp_path, corrupt_magic=True))


def test_channel_count_mismatch(tmp_path):
    cmeg = write_cerca(tmp_path)
    cmeg.with_name("rec_channels.tsv").write_text("name\ttype\tunits\nA1\tMEG\tV\n")
    with pytest.raises(ReaderError, match="channels"):
        read_cerca(cmeg)


CFG = """
rules:
  - name: cerca
    pattern: '^S(?P<s>\\d+)_(?P<t>[a-z]+)/.*_meg\\.cMEG$'
    datatype: meg
    entities: {sub: '{s}', task: '{t}'}
"""


@pytest.fixture
def cerca_source(tmp_path):
    src = tmp_path / "src"
    write_cerca(src / "S01_rest")
    return src


def convert(src, out, tmp_path):
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text(CFG)
    return main(["convert", str(src), str(out), "-c", str(cfg)])


def test_cerca_to_bids_roundtrip(cerca_source, tmp_path, capsys):
    out = tmp_path / "bids"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert convert(cerca_source, out, tmp_path) == 0
    fif = out / "sub-01/meg/sub-01_task-rest_meg.fif"
    assert fif.exists()
    sidecar = json.loads((out / "sub-01/meg/sub-01_task-rest_meg.json").read_text())
    assert sidecar["Manufacturer"] == "Cerca Magnetics" and sidecar["SensorType"] == "OPM"
    back = mne.io.read_raw_fif(fif, preload=True, verbose="error")
    source = read_cerca(cerca_source / "S01_rest" / "rec_meg.cMEG")
    assert back.ch_names == source.ch_names
    assert back.info["sfreq"] == SFREQ
    assert np.allclose(back.get_data(), source.get_data())
    events = (out / "sub-01/meg/sub-01_task-rest_events.tsv").read_text()
    assert events.count("Trigger") == 2


def test_no_dates_reach_output(cerca_source, tmp_path):
    out = tmp_path / "bids"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert convert(cerca_source, out, tmp_path) == 0
    forbidden = [DATE.encode(), b"10:11:12", b"SessionInfo"]
    for path in out.rglob("*"):
        if path.is_file():
            blob = path.read_bytes()
            assert not any(f in blob for f in forbidden), path
    scans = next(out.rglob("*_scans.tsv")).read_text()
    assert "n/a" in scans.splitlines()[1]


def test_missing_companion_skips_only_that_recording(cerca_source, tmp_path, capsys):
    write_cerca(cerca_source / "S02_rest", channels=False)
    out = tmp_path / "bids"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert convert(cerca_source, out, tmp_path) == 1
    text = capsys.readouterr().out
    assert "_channels.tsv" in text
    assert (out / "sub-01/meg/sub-01_task-rest_meg.fif").exists()
    assert not (out / "sub-02").exists()


def test_coordsystem_reflects_device_frame(cerca_source, tmp_path):
    out = tmp_path / "bids"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert convert(cerca_source, out, tmp_path) == 0
    cs = json.loads((out / "sub-01/meg/sub-01_coordsystem.json").read_text())
    assert cs["MEGCoordinateSystem"] == "Other"
    assert "Cerca" in cs["MEGCoordinateSystemDescription"] and cs["MEGCoordinateUnits"] == "m"


def test_coordsystem_without_geometry(tmp_path):
    src = tmp_path / "src"
    write_cerca(src / "S01_rest", helm=False)
    out = tmp_path / "bids"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert convert(src, out, tmp_path) == 0
    cs = json.loads((out / "sub-01/meg/sub-01_coordsystem.json").read_text())
    assert "No sensor geometry" in cs["MEGCoordinateSystemDescription"]


def test_layout_file_via_config_reader_options(tmp_path):
    src = tmp_path / "src"
    write_cerca(src / "S01_rest", helm=False)
    layout = write_cerca(tmp_path / "lay", "lay").with_name("lay_HelmConfig.tsv")
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text(CFG + f"    reader_options: {{layout: '{layout}'}}\n")
    out = tmp_path / "bids"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert main(["convert", str(src), str(out), "-c", str(cfg)]) == 0
    cs = json.loads((out / "sub-01/meg/sub-01_coordsystem.json").read_text())
    assert "Cerca" in cs["MEGCoordinateSystemDescription"]
