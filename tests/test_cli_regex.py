import json
import warnings

import pytest

from cerca_fixture import write_cerca
from conftest import make_raw
from mieeg2bids.cli import main

REGEX = r"^S(?P<subject>\d+)_(?P<task>[a-z]+)_raw\.fif$"


@pytest.fixture
def flat(tmp_path):
    """Source with flat names; no config file anywhere."""
    src = tmp_path / "src"
    src.mkdir()
    make_raw("eeg").save(src / "S01_rest_raw.fif")
    make_raw("ieeg").save(src / "S02_rest_raw.fif")
    make_raw("meg").save(src / "S03_rest_raw.fif")
    return src


def convert(src, out, *extra):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return main(["convert", str(src), str(out), *extra])


def test_help_lists_new_options(capsys):
    with pytest.raises(SystemExit):
        main(["convert", "--help"])
    text = capsys.readouterr().out
    for flag in ("--regex", "--datatype", "--ieeg-type", "--config", "--dry-run"):
        assert flag in text


def test_invalid_datatype_value_lists_choices(flat, tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["convert", str(flat), str(tmp_path / "o"), "--datatype", "xyz"])
    assert exc.value.code == 2
    assert "eeg" in capsys.readouterr().err


def test_ieeg_type_requires_ieeg_datatype(flat, tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["convert", str(flat), str(tmp_path / "o"), "--ieeg-type", "seeg"])
    assert "--datatype ieeg" in capsys.readouterr().err


def test_regex_without_config_infers_datatype(flat, tmp_path, capsys):
    out = tmp_path / "bids"
    assert convert(flat, out, "--regex", REGEX) == 0
    assert (out / "sub-01/eeg/sub-01_task-rest_eeg.json").exists()
    assert (out / "sub-02/ieeg/sub-02_task-rest_ieeg.json").exists()
    assert (out / "sub-03/meg/sub-03_task-rest_meg.fif").exists()


def test_dry_run_shows_inferred_datatype(flat, tmp_path, capsys):
    assert convert(flat, tmp_path / "o", "--regex", REGEX, "--dry-run") == 0
    printed = capsys.readouterr().out
    assert "S01_rest_raw.fif -> sub-01/eeg/sub-01_task-rest_eeg" in printed
    assert "S02_rest_raw.fif -> sub-02/ieeg/sub-02_task-rest_ieeg" in printed
    assert "S03_rest_raw.fif -> sub-03/meg/sub-03_task-rest_meg" in printed
    assert not (tmp_path / "o").exists()


@pytest.mark.parametrize(
    "regex",
    ["(", r"(?P<subject>\d+)", r"(?P<task>[a-z]+)", r"(?P<subject>\d+)(?P<task>a)(?P<foo>b)"],
)
def test_bad_regex_exits_before_converting(flat, tmp_path, regex, capsys):
    out = tmp_path / "bids"
    assert convert(flat, out, "--regex", regex) == 2
    assert "error" in capsys.readouterr().err
    assert not out.exists()


def test_non_matching_files_reported_unmapped(flat, tmp_path, capsys):
    make_raw("eeg").save(flat / "other.fif")
    assert convert(flat, tmp_path / "o", "--regex", REGEX) == 0
    assert "unmapped   other.fif" in capsys.readouterr().out


def test_key_label_default_without_regex_or_config(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_raw("eeg").save(src / "sub-01_ses-02_task-rest_run-3_raw.fif")
    out = tmp_path / "bids"
    assert convert(src, out) == 0
    assert (out / "sub-01/ses-02/eeg/sub-01_ses-02_task-rest_run-3_eeg.json").exists()


def test_regex_with_config_keeps_participants(flat, tmp_path, capsys):
    cfg = tmp_path / "c.yaml"
    cfg.write_text(
        "rules:\n- {name: ignored, datatype: meg, regex: 'nomatch(?P<subject>1)(?P<task>t)'}\n"
        "participants:\n  '01': {age: 30}\n"
    )
    out = tmp_path / "bids"
    assert convert(flat, out, "--regex", REGEX, "--config", str(cfg)) == 0
    assert "replaces the rules" in capsys.readouterr().err
    tsv = (out / "participants.tsv").read_text()
    assert "age" in tsv and "30" in tsv
    assert (out / "sub-01/eeg/sub-01_task-rest_eeg.json").exists()


def test_ambiguous_datatype_reported_with_hint(tmp_path, capsys):
    import mne
    import numpy as np

    src = tmp_path / "src"
    src.mkdir()
    info = mne.create_info(["m", "s"], 100.0, ["mag", "seeg"])
    mne.io.RawArray(np.zeros((2, 500)), info, verbose="error").save(src / "S01_rest_raw.fif")
    out = tmp_path / "bids"
    assert convert(src, out, "--regex", REGEX) == 1
    text = capsys.readouterr().out
    assert "invalid" in text and "--datatype" in text
    assert not (out / "sub-01").exists()


def test_datatype_override_ieeg_with_eeg_channels(flat, tmp_path, capsys):
    src = tmp_path / "eegsrc"
    src.mkdir()
    make_raw("eeg").save(src / "S01_rest_raw.fif")
    out = tmp_path / "bids"
    assert convert(src, out, "--regex", REGEX, "--datatype", "ieeg") == 1
    assert "--ieeg-type" in capsys.readouterr().out
    assert convert(src, out, "--regex", REGEX, "--datatype", "ieeg", "--ieeg-type", "ecog") == 0
    channels = (out / "sub-01/ieeg/sub-01_task-rest_channels.tsv").read_text()
    assert "ECOG" in channels
    assert "retyped to ecog" in capsys.readouterr().out


def test_datatype_override_reports_unsupported(flat, tmp_path, capsys):
    out = tmp_path / "bids"
    assert convert(flat, out, "--regex", REGEX, "--datatype", "meg") == 1
    text = capsys.readouterr().out
    assert "no MEG channels" in text
    assert (out / "sub-03/meg/sub-03_task-rest_meg.fif").exists()


def test_eeg_override_on_meg_recording_planned_as_meg(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    make_raw("meg").save(src / "S01_rest_raw.fif")
    assert convert(src, tmp_path / "o", "--regex", REGEX, "--datatype", "eeg", "--dry-run") == 0
    printed = capsys.readouterr().out
    assert "sub-01/meg/sub-01_task-rest_meg" in printed and "stored as meg" in printed


def test_cerca_needs_no_full_read_for_datatype(tmp_path, capsys):
    src = tmp_path / "src"
    write_cerca(src / "S01_rest")
    rx = r"^S(?P<subject>\d+)_(?P<task>[a-z]+)/.*_meg\.cMEG$"
    assert convert(src, tmp_path / "o", "--regex", rx, "--dry-run") == 0
    assert "sub-01/meg/sub-01_task-rest_meg" in capsys.readouterr().out


def test_dataset_metadata_from_config_still_applies(flat, tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text("dataset: {name: Study, authors: [Ann], license: CC0}\n")
    out = tmp_path / "bids"
    assert convert(flat, out, "--regex", REGEX, "--config", str(cfg)) == 0
    desc = json.loads((out / "dataset_description.json").read_text())
    assert desc["Name"] == "Study" and desc["License"] == "CC0"
