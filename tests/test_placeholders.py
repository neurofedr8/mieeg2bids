import json
import re
import warnings

import pytest

from conftest import make_raw
from mieeg2bids.cli import main

REGEX = r"^S(?P<subject>\d+)_(?P<task>[a-z]+)_raw\.fif$"
DATE = re.compile(r"\d{4}-\d{2}-\d{2}|\d{2}:\d{2}:\d{2}|\d{4}/\d{2}/\d{2}")


@pytest.fixture
def src(tmp_path):
    d = tmp_path / "src"
    d.mkdir()
    make_raw("eeg").save(d / "S01_rest_raw.fif")
    make_raw("eeg").save(d / "S02_rest_raw.fif")
    return d


def run(src, out, *extra):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return main(["convert", str(src), str(out), "--regex", REGEX, *extra])


def test_minimal_run_creates_all_dataset_files(src, tmp_path, capsys):
    out = tmp_path / "bids"
    assert run(src, out) == 0
    for name in ("dataset_description.json", "README", "CHANGES", "participants.tsv",
                 "participants.json"):
        assert (out / name).exists(), name
    desc = json.loads((out / "dataset_description.json").read_text())
    assert desc["Name"].startswith("TODO") and desc["Authors"][0].startswith("TODO")
    assert desc["License"].startswith("TODO") and desc["BIDSVersion"]
    assert "TODO" in (out / "README").read_text() and "TODO" in (out / "CHANGES").read_text()


def test_participants_lists_all_subjects_with_na(src, tmp_path):
    out = tmp_path / "bids"
    assert run(src, out) == 0
    rows = [ln.split("\t") for ln in (out / "participants.tsv").read_text().splitlines()]
    assert [r[0] for r in rows[1:]] == ["sub-01", "sub-02"]
    assert all("n/a" in r[1:] for r in rows[1:])  # unknown attributes are n/a


def test_report_names_placeholder_files(src, tmp_path, capsys):
    run(src, tmp_path / "bids")
    line = next(ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("Placeholders"))
    for name in ("dataset_description.json", "README", "CHANGES"):
        assert name in line


def test_fully_configured_description_not_reported(src, tmp_path, capsys):
    cfg = tmp_path / "c.yaml"
    cfg.write_text("dataset: {name: Study, authors: [Ann], license: CC0}\n")
    out = tmp_path / "bids"
    assert run(src, out, "--config", str(cfg)) == 0
    desc = json.loads((out / "dataset_description.json").read_text())
    assert desc["Name"] == "Study" and desc["Authors"] == ["Ann"] and "TODO" not in str(desc)
    line = next(ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("Placeholders"))
    assert "dataset_description.json" not in line and "README" in line


def test_extra_participant_columns_get_todo_description(src, tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text("participants: {'01': {group: patient}}\n")
    out = tmp_path / "bids"
    assert run(src, out, "--config", str(cfg)) == 0
    described = json.loads((out / "participants.json").read_text())
    assert described["group"]["Description"].startswith("TODO")
    assert "patient" in (out / "participants.tsv").read_text()


def test_edits_survive_rerun_and_new_subjects_are_added(src, tmp_path, capsys):
    out = tmp_path / "bids"
    assert run(src, out) == 0
    desc_path = out / "dataset_description.json"
    desc = json.loads(desc_path.read_text())
    desc["Name"] = "My study"
    desc_path.write_text(json.dumps(desc, indent=4))
    (out / "README").write_text("Hand written readme\n")
    (out / "CHANGES").write_text("1.0.0\n  - released\n")
    before = {n: (out / n).read_bytes() for n in ("dataset_description.json", "README", "CHANGES")}
    rows_before = (out / "participants.tsv").read_text().splitlines()

    make_raw("eeg").save(src / "S03_rest_raw.fif")
    capsys.readouterr()
    assert run(src, out) == 0
    for name, content in before.items():
        assert (out / name).read_bytes() == content, name
    rows_after = (out / "participants.tsv").read_text().splitlines()
    assert rows_after[: len(rows_before)] == rows_before
    assert rows_after[-1].startswith("sub-03")
    line = next(ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("Placeholders"))
    assert "README" not in line and "CHANGES" not in line  # edited, so no longer reported


def test_no_dates_in_placeholder_files(src, tmp_path):
    out = tmp_path / "bids"
    assert run(src, out) == 0
    for name in ("dataset_description.json", "README", "CHANGES", "participants.json"):
        assert not DATE.search((out / name).read_text()), name
    changes = (out / "CHANGES").read_text()
    assert re.match(r"^1\.0\.0\n", changes) and "TODO" in changes


def test_dry_run_creates_no_files(src, tmp_path):
    out = tmp_path / "bids"
    assert run(src, out, "--dry-run") == 0
    assert not out.exists()


@pytest.mark.parametrize("existing", [["README.md"], ["README.txt"], ["README", "README.md"]])
def test_existing_readme_variants_do_not_break_conversion(src, tmp_path, existing):
    out = tmp_path / "bids"
    out.mkdir()
    for name in existing:
        (out / name).write_text(f"mine {name}\n")
    assert run(src, out) == 0
    assert sorted(p.name for p in out.glob("README*")) == sorted(existing)
    for name in existing:
        assert (out / name).read_text() == f"mine {name}\n"


def test_eeg_is_added_next_to_existing_mri_and_keeps_its_participant_values(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_raw("eeg").save(src / "S01_ses01_rest_raw.fif")
    make_raw("eeg").save(src / "S02_ses01_rest_raw.fif")
    out = tmp_path / "bids"
    anat = out / "sub-01" / "ses-01" / "anat"
    anat.mkdir(parents=True)
    (anat / "sub-01_ses-01_T1w.nii.gz").write_bytes(b"")
    scans = out / "sub-01" / "ses-01" / "sub-01_ses-01_scans.tsv"
    scans.write_text("filename\nanat/sub-01_ses-01_T1w.nii.gz\n")
    (out / "participants.tsv").write_text("participant_id\tage\tsex\nsub-01\t30\tF\n")
    mri_json = {"age": {"Description": "MRI age"}}
    (out / "participants.json").write_text(json.dumps(mri_json))
    regex = r"^S(?P<subject>\d+)_ses(?P<session>\d+)_(?P<task>[a-z]+)_raw\.fif$"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert main(["convert", str(src), str(out), "--regex", regex]) == 0
        assert main(["convert", str(src), str(out), "--regex", regex]) == 0  # idempotent
    assert list((out / "sub-01" / "ses-01" / "eeg").glob("*_eeg.json"))
    assert list((out / "sub-02" / "ses-01" / "eeg").glob("*_eeg.json"))
    assert "T1w" in scans.read_text() and "_eeg." in scans.read_text()
    rows = [ln.split("\t") for ln in (out / "participants.tsv").read_text().splitlines()]
    assert rows[0][:3] == ["participant_id", "age", "sex"]
    assert rows[1][:3] == ["sub-01", "30", "F"]
    assert rows[2][0] == "sub-02"
    assert json.loads((out / "participants.json").read_text())["age"] == mri_json["age"]
