import hashlib
import json
import shutil

import pytest

from conftest import make_raw
from mieeg2bids.cli import main
from mieeg2bids.convert import run_validator
from mieeg2bids.readers import ReaderError, read_recording, register_reader


def tree_hash(root):
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*")) if p.is_file()
    }


def run(source, out, cfg, *extra):
    return main(["convert", str(source), str(out), "--config", str(cfg), *extra])


def test_reader_registry_default_and_custom(source, tmp_path):
    raw = read_recording(source / "eeg" / "S01_rest_raw.fif")
    assert len(raw.ch_names) == 4
    register_reader(".custom", lambda p: make_raw("eeg"))
    assert read_recording(tmp_path / "x.custom") is not None
    with pytest.raises(ReaderError):
        read_recording(tmp_path / "nonexistent.fif")
    with pytest.raises(ReaderError, match="unknown reader"):
        read_recording(tmp_path / "x.fif", reader="nope")


def test_convert_all_datatypes(source, config_path, tmp_path, capsys):
    out = tmp_path / "bids"
    assert run(source, out, config_path) == 0
    assert (out / "dataset_description.json").exists()
    assert (out / "participants.tsv").exists()
    assert (out / "sub-01/eeg/sub-01_task-rest_eeg.json").exists()
    assert (out / "sub-01/eeg/sub-01_task-rest_channels.tsv").exists()
    assert (out / "sub-01/eeg/sub-01_task-rest_events.tsv").exists()
    assert (out / "sub-01/ieeg/sub-01_task-rest_ieeg.json").exists()
    assert list((out / "sub-01/meg").glob("sub-01_task-rest_meg.fif"))
    assert (out / "sub-01/meg/sub-01_task-rest_meg.json").exists()
    assert (out / "sub-02/eeg/sub-02_task-rest_eeg.json").exists()
    desc = json.loads((out / "dataset_description.json").read_text())
    assert desc["Name"] == "Test dataset"
    participants = (out / "participants.tsv").read_text()
    assert "age" in participants and "30" in participants


def test_dry_run_writes_nothing(source, config_path, tmp_path, capsys):
    out = tmp_path / "bids"
    assert run(source, out, config_path, "--dry-run") == 0
    assert not out.exists()
    printed = capsys.readouterr().out
    assert "eeg/S01_rest_raw.fif -> sub-01/eeg/sub-01_task-rest_eeg" in printed


def test_rerun_skips_and_overwrite_replaces(source, config_path, tmp_path, capsys):
    out = tmp_path / "bids"
    run(source, out, config_path)
    before = tree_hash(out)
    capsys.readouterr()
    assert run(source, out, config_path) == 0
    text = capsys.readouterr().out
    assert "converted" not in text.split("Summary:")[1].split("\n")[0]
    assert "skipped" in text
    assert tree_hash(out) == before
    assert run(source, out, config_path, "--overwrite") == 0
    assert "converted" in capsys.readouterr().out


def test_changed_source_is_reconverted(source, config_path, tmp_path, capsys):
    out = tmp_path / "bids"
    run(source, out, config_path)
    capsys.readouterr()
    make_raw("eeg", secs=7).save(source / "eeg" / "S02_rest_raw.fif", overwrite=True)
    assert run(source, out, config_path, "--overwrite") == 0


def test_bad_file_reported_others_convert(source, config_path, tmp_path, capsys):
    (source / "eeg" / "S03_rest_raw.fif").write_bytes(b"not a fif file")
    out = tmp_path / "bids"
    assert run(source, out, config_path) == 1
    text = capsys.readouterr().out
    assert "S03_rest_raw.fif" in text and "cannot read" in text  # caught while planning
    assert (out / "sub-01/eeg/sub-01_task-rest_eeg.json").exists()


def test_collision_writes_nothing(source, config_path, tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text(
        "rules:\n- {name: a, datatype: eeg,"
        " regex: '^eeg/.*S(?P<subject>\\d+)_(?P<task>[a-z]+)_raw'}\n"
    )
    (source / "eeg" / "S01_rest_raw.fif").rename(source / "eeg" / "A_S01_rest_raw.fif")
    make_raw("eeg").save(source / "eeg" / "B_S01_rest_raw.fif")
    out = tmp_path / "bids"
    assert run(source, out, cfg) == 1
    assert not (out / "sub-01").exists()
    assert (out / "sub-02/eeg/sub-02_task-rest_eeg.json").exists()


def test_source_untouched(source, config_path, tmp_path):
    (source / "eeg" / "bad_raw.fif").write_bytes(b"junk")
    before = tree_hash(source)
    run(source, tmp_path / "bids", config_path)
    assert tree_hash(source) == before


def test_validator_not_available(source, config_path, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert "not performed" in run_validator(tmp_path)
    assert run(source, tmp_path / "bids", config_path, "--validate") == 0
    assert "Validation: not performed" in capsys.readouterr().out


def test_validator_result_reported(tmp_path, monkeypatch):
    script = tmp_path / "bids-validator"
    script.write_text("#!/bin/sh\necho 'all good'\nexit 0\n")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    assert run_validator(tmp_path).startswith("passed")


def test_cli_config_error(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_text("rules: not-a-list\n")
    assert main(["convert", str(tmp_path), str(tmp_path / "o"), "-c", str(bad)]) == 2
    assert "error" in capsys.readouterr().err


def test_help(capsys):
    with pytest.raises(SystemExit):
        main(["convert", "--help"])
    assert "--dry-run" in capsys.readouterr().out


def test_event_names_and_participant_values_in_output(source, config_path, tmp_path):
    out = tmp_path / "bids"
    run(source, out, config_path)
    events = (out / "sub-01/eeg/sub-01_task-rest_events.tsv").read_text()
    assert "stim" in events and "resp" in events
    lines = events.splitlines()[1:]
    assert len(lines) == 2, "each annotation must be written once"
    assert [ln.split("\t")[3] for ln in lines] == ["1", "2"]  # configured event codes
    rows = [r.split("\t") for r in (out / "participants.tsv").read_text().splitlines()]
    header, first = rows[0], dict(zip(rows[0], rows[1], strict=False))
    assert first["participant_id"] == "sub-01"
    assert first["age"] == "30" and first["sex"] == "F"
    assert "age" in header
