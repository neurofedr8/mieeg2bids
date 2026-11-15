import re

import pytest

from conftest import make_raw
from mieeg2bids import entities
from mieeg2bids.cli import main
from mieeg2bids.config import load_config
from mieeg2bids.planner import make_plan
from mieeg2bids.readers import _HEADER_REGISTRY, register_header_entities


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("sub-01_ses-02_task-rest_run-3_raw.fif", {"sub": "01", "ses": "02", "task": "rest", "run": "3"}),
        ("task-rest_sub-01_run-1.ds", {"sub": "01", "task": "rest", "run": "1"}),
        ("sub-01_task-rest_meg.fif.gz", {"sub": "01", "task": "rest"}),
        ("x_sub-A1_other-9_task-b_tsss.fif", {"sub": "A1", "task": "b"}),
    ],
)
def test_key_label_extraction(name, expected):
    result = entities.from_key_labels(name)
    assert result.entities == expected and not result.errors


def test_key_label_duplicate_conflict_and_repeat():
    conflict = entities.from_key_labels("sub-01_sub-02_task-x.fif")
    assert conflict.errors[0][0] == "ambiguous" and "01, 02" in conflict.errors[0][1]
    repeated = entities.from_key_labels("sub-01_sub-01_task-x.fif")
    assert repeated.entities["sub"] == "01" and not repeated.errors


def test_key_label_invalid_labels():
    assert entities.from_key_labels("sub-01-b_task-x.fif").errors[0][0] == "invalid"
    assert "digits" in entities.from_key_labels("sub-1_task-x_run-first.fif").errors[0][1]
    # case variants are not tokens: reported as missing, never normalised
    missing = entities.require(entities.from_key_labels("Sub-01_task-x.fif"))
    assert any("'sub'" in m for _, m in missing.errors)


def test_run_zero_padding_preserved():
    assert entities.from_key_labels("sub-1_task-x_run-007.fif").entities["run"] == "007"


def test_regex_extraction_and_no_match():
    pat = re.compile(r"^S(?P<subject>\d+)_(?P<session>\d+)_(?P<task>[a-z]+)_(?P<run>\d+)\.")
    got = entities.from_regex(pat, "S12_02_rest_1.edf")
    assert got.entities == {"sub": "12", "ses": "02", "task": "rest", "run": "1"}
    assert entities.from_regex(pat, "other.edf") is None


def test_parent_directory_ignored_by_key_labels(tmp_path):
    src = tmp_path / "src" / "sub-99"
    src.mkdir(parents=True)
    make_raw("eeg").save(src / "sub-01_task-rest_raw.fif")
    cfg = tmp_path / "c.yaml"
    cfg.write_text("rules:\n- {name: a, datatype: eeg}\n")
    (item,) = make_plan(tmp_path / "src", load_config(cfg))
    assert item.entities["sub"] == "01"


@pytest.fixture
def header_registry():
    saved = dict(_HEADER_REGISTRY)
    yield
    _HEADER_REGISTRY.clear()
    _HEADER_REGISTRY.update(saved)


def _plan(tmp_path, rules_yaml, files):
    src = tmp_path / "src"
    src.mkdir()
    for f in files:
        make_raw("eeg").save(src / f)
    cfg = tmp_path / "c.yaml"
    cfg.write_text("rules:\n" + rules_yaml)
    return make_plan(src, load_config(cfg))


REGEX_RULE = r"- {name: a, datatype: eeg, regex: '^(?:S(?P<subject>\d+)_)?(?P<task>[a-z]+)_raw'}" + "\n"


def test_header_only_subject(tmp_path, header_registry):
    register_header_entities(".fif", lambda p: {"sub": "77"})
    (item,) = _plan(tmp_path, REGEX_RULE, ["rest_raw.fif"])
    assert item.ok and item.entities == {"sub": "77", "task": "rest"}


def test_header_and_regex_mixed(tmp_path, header_registry):
    register_header_entities(".fif", lambda p: {"sub": "77"})
    (item,) = _plan(tmp_path, REGEX_RULE, ["rest_raw.fif"])
    assert item.entities["task"] == "rest" and item.entities["sub"] == "77"


def test_regex_only_without_header(tmp_path):
    (item,) = _plan(tmp_path, REGEX_RULE, ["S05_rest_raw.fif"])
    assert item.entities == {"sub": "05", "task": "rest"}


def test_header_and_regex_agree(tmp_path, header_registry):
    register_header_entities(".fif", lambda p: {"sub": "05"})
    (item,) = _plan(tmp_path, REGEX_RULE, ["S05_rest_raw.fif"])
    assert item.ok and item.entities["sub"] == "05"


def test_header_regex_conflict_not_converted(tmp_path, header_registry, capsys):
    register_header_entities(".fif", lambda p: {"sub": "01"})
    src = tmp_path / "src"
    src.mkdir()
    make_raw("eeg").save(src / "S02_rest_raw.fif")
    cfg = tmp_path / "c.yaml"
    cfg.write_text("rules:\n" + REGEX_RULE)
    (item,) = make_plan(src, load_config(cfg))
    assert item.status == "conflict" and "header says '01'" in item.problems[0]
    out = tmp_path / "bids"
    assert main(["convert", str(src), str(out), "-c", str(cfg)]) == 1
    text = capsys.readouterr().out
    assert "conflict" in text and "S02_rest_raw.fif" in text
    assert not (out / "sub-01").exists() and not (out / "sub-02").exists()


def test_header_read_failure_is_reported(tmp_path, header_registry):
    def boom(path):
        raise OSError("bad header")

    register_header_entities(".fif", boom)
    (item,) = _plan(tmp_path, REGEX_RULE, ["S05_rest_raw.fif"])
    assert item.status == "invalid" and "cannot read header" in item.problems[0]


def test_errors_surface_in_dry_run_and_report(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    for name in ("sub-01_task-rest.fif", "no_labels.fif", "sub-1_sub-2_task-x.fif", "sub-1-b_task-y.fif"):
        make_raw("eeg").save(src / name)
    cfg = tmp_path / "c.yaml"
    cfg.write_text("rules:\n- {name: a, datatype: eeg}\n")
    assert main(["convert", str(src), str(tmp_path / "o"), "-c", str(cfg), "--dry-run"]) == 0
    dry = capsys.readouterr().out
    assert "planned    sub-01_task-rest.fif -> sub-01/eeg/sub-01_task-rest_eeg" in dry
    assert "invalid    no_labels.fif" in dry and "required entity 'sub'" in dry
    assert "ambiguous  sub-1_sub-2_task-x.fif" in dry and "invalid sub label" in dry
    assert main(["convert", str(src), str(tmp_path / "o"), "-c", str(cfg)]) == 1
    report = capsys.readouterr().out
    assert "converted  sub-01_task-rest.fif" in report
    assert "ambiguous" in report and "invalid" in report
    assert (tmp_path / "o/sub-01/eeg/sub-01_task-rest_eeg.json").exists()
    assert not (tmp_path / "o/sub-1").exists()
