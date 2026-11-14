from conftest import make_raw
from mieeg2bids.config import load_config
from mieeg2bids.planner import make_plan


def test_plan_entities(source, config_path):
    items = make_plan(source, load_config(config_path))
    by_rel = {i.rel: i for i in items}
    item = by_rel["eeg/S01_rest_raw.fif"]
    assert item.ok and item.entities == {"sub": "01", "task": "rest"}
    assert item.bids_rel == "sub-01/eeg/sub-01_task-rest_eeg"
    assert by_rel["meg/S01_rest_raw.fif"].bids_rel == "sub-01/meg/sub-01_task-rest_meg"


def test_unmapped(source, config_path):
    make_raw("eeg").save(source / "other_raw.fif")
    item = {i.rel: i for i in make_plan(source, load_config(config_path))}["other_raw.fif"]
    assert item.status == "unmapped"


def test_ambiguous(source, tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text(
        "rules:\n"
        "- {name: a, pattern: 'S(?P<s>\\d+)_(?P<t>[a-z]+)', datatype: eeg, entities: {sub: '{s}', task: '{t}'}}\n"
        "- {name: b, pattern: 'eeg/', datatype: eeg, entities: {sub: '9', task: 'x'}}\n"
    )
    item = {i.rel: i for i in make_plan(source, load_config(cfg))}["eeg/S01_rest_raw.fif"]
    assert item.status == "ambiguous"


def test_invalid_label(source, tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text(
        "rules:\n- {name: a, pattern: 'S(?P<s>\\d+)_(?P<t>[a-z]+)_raw', datatype: eeg, entities: {sub: '{s}_x', task: '{t}'}}\n"
    )
    item = make_plan(source, load_config(cfg))[0]
    assert item.status == "invalid" and "sub" in item.problems[0]


def test_collision_writes_nothing(source, tmp_path):
    (source / "eeg" / "copy").mkdir()
    make_raw("eeg").save(source / "eeg" / "copy" / "S01_rest_raw.fif")
    cfg = tmp_path / "c.yaml"
    cfg.write_text(
        "rules:\n- {name: a, pattern: '^eeg/.*S(?P<s>\\d+)_(?P<t>[a-z]+)_raw', datatype: eeg, entities: {sub: '{s}', task: '{t}'}}\n"
    )
    items = [i for i in make_plan(source, load_config(cfg)) if i.rel.startswith("eeg/") and "S01" in i.rel]
    assert len(items) == 2 and all(i.status == "collision" for i in items)
    assert all(not i.ok for i in items)


def test_optional_entities(source, tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text(
        "rules:\n- {name: a, pattern: 'eeg/S(?P<s>\\d+)_(?P<t>[a-z]+)_raw', datatype: eeg,"
        " entities: {sub: '{s}', task: '{t}', ses: '2', run: '03'}}\n"
    )
    item = make_plan(source, load_config(cfg))[0]
    assert item.bids_rel == "sub-01/ses-2/eeg/sub-01_ses-2_task-rest_run-03_eeg"
