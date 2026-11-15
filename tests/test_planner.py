from conftest import make_raw
from mieeg2bids.config import load_config
from mieeg2bids.planner import make_plan


def cfg_from(tmp_path, rules_yaml):
    path = tmp_path / "c.yaml"
    path.write_text("rules:\n" + rules_yaml)
    return load_config(path)


def plan_by_rel(source, cfg):
    return {i.rel: i for i in make_plan(source, cfg)}


def test_plan_entities(source, config_path):
    by_rel = plan_by_rel(source, load_config(config_path))
    item = by_rel["eeg/S01_rest_raw.fif"]
    assert item.ok and item.entities == {"sub": "01", "task": "rest"}
    assert item.bids_rel == "sub-01/eeg/sub-01_task-rest_eeg"
    assert by_rel["meg/S01_rest_raw.fif"].bids_rel == "sub-01/meg/sub-01_task-rest_meg"


def test_unmapped(source, config_path):
    make_raw("eeg").save(source / "other_raw.fif")
    assert plan_by_rel(source, load_config(config_path))["other_raw.fif"].status == "unmapped"


def test_regex_that_does_not_match_is_listed_unmapped(source, tmp_path):
    cfg = cfg_from(tmp_path, "- {name: a, datatype: eeg, regex: '^nomatch(?P<subject>1)(?P<task>t)'}\n")
    item = plan_by_rel(source, cfg)["eeg/S01_rest_raw.fif"]
    assert item.status == "unmapped" and not item.ok


def test_ambiguous(source, tmp_path):
    regex = r"S(?P<subject>\d+)_(?P<task>[a-z]+)"
    cfg = cfg_from(
        tmp_path,
        f"- {{name: a, datatype: eeg, regex: '^eeg/{regex}'}}\n"
        f"- {{name: b, datatype: eeg, regex: '{regex}_raw'}}\n",
    )
    item = plan_by_rel(source, cfg)["eeg/S01_rest_raw.fif"]
    assert item.status == "ambiguous" and "a, b" in item.problems[0]


def test_invalid_label_not_converted(source, tmp_path):
    cfg = cfg_from(
        tmp_path,
        r"- {name: a, datatype: eeg, regex: '^eeg/S(?P<subject>\d+_)(?P<task>[a-z]+)_raw'}" + "\n",
    )
    item = plan_by_rel(source, cfg)["eeg/S01_rest_raw.fif"]
    assert item.status == "invalid" and "invalid sub label" in item.problems[0]
    assert item.bids_rel is None


def test_label_stricter_than_bidspath(source, tmp_path):
    # BIDSPath accepts "." in labels; the BIDS spec (and our rule) requires alphanumeric.
    make_raw("eeg").save(source / "eeg" / "S01.x_rest_raw.fif")
    cfg = cfg_from(
        tmp_path, r"- {name: a, datatype: eeg, regex: '^eeg/S(?P<subject>[\d.x]+)_(?P<task>[a-z]+)_raw'}" + "\n"
    )
    assert plan_by_rel(source, cfg)["eeg/S01.x_rest_raw.fif"].status == "invalid"


def test_collision_writes_nothing(source, tmp_path):
    (source / "eeg" / "copy").mkdir()
    make_raw("eeg").save(source / "eeg" / "copy" / "S01_rest_raw.fif")
    cfg = cfg_from(
        tmp_path,
        r"- {name: a, datatype: eeg, regex: '^eeg/.*S(?P<subject>\d+)_(?P<task>[a-z]+)_raw'}" + "\n",
    )
    items = [i for i in make_plan(source, cfg) if i.rel.startswith("eeg/") and "S01" in i.rel]
    assert len(items) == 2 and all(i.status == "collision" and not i.ok for i in items)


def test_optional_groups_captured_or_absent(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_raw("eeg").save(src / "S01_2_rest_03_raw.fif")
    make_raw("eeg").save(src / "S02_rest_raw.fif")
    cfg = cfg_from(
        tmp_path,
        r"- {name: a, datatype: eeg, regex: '^S(?P<subject>\d+)(?:_(?P<session>\d))?_(?P<task>[a-z]+)(?:_(?P<run>\d+))?_raw'}"
        + "\n",
    )
    by_rel = plan_by_rel(src, cfg)
    assert by_rel["S01_2_rest_03_raw.fif"].bids_rel == "sub-01/ses-2/eeg/sub-01_ses-2_task-rest_run-03_eeg"
    assert by_rel["S02_rest_raw.fif"].bids_rel == "sub-02/eeg/sub-02_task-rest_eeg"


def test_rule_without_regex_uses_key_labels(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_raw("eeg").save(src / "task-rest_sub-01_ses-2_run-1_raw.fif")
    make_raw("eeg").save(src / "no_labels_raw.fif")
    make_raw("eeg").save(src / "sub-01_sub-02_task-x.fif")
    cfg = cfg_from(tmp_path, "- {name: a, datatype: eeg}\n")
    by_rel = plan_by_rel(src, cfg)
    assert by_rel["task-rest_sub-01_ses-2_run-1_raw.fif"].entities == {
        "sub": "01", "ses": "2", "task": "rest", "run": "1"}
    assert by_rel["no_labels_raw.fif"].status == "invalid"
    assert "required entity 'sub'" in by_rel["no_labels_raw.fif"].problems[0]
    assert by_rel["sub-01_sub-02_task-x.fif"].status == "ambiguous"
