import pytest

from mieeg2bids.config import ConfigError, load_config


def write(tmp_path, text):
    p = tmp_path / "c.yaml"
    p.write_text(text)
    return p


def test_valid_config(config_path):
    cfg = load_config(config_path)
    assert [r.name for r in cfg.rules] == ["eeg", "ieeg", "meg"]
    assert cfg.dataset.name == "Test dataset"


def test_unknown_entity(tmp_path):
    p = write(tmp_path, "rules:\n- {name: a, pattern: x, datatype: eeg, entities: {sub: '1', task: t, foo: 'x'}}\n")
    with pytest.raises(ConfigError, match="unknown entities"):
        load_config(p)


def test_missing_required_entity(tmp_path):
    p = write(tmp_path, "rules:\n- {name: a, pattern: x, datatype: eeg, entities: {sub: '1'}}\n")
    with pytest.raises(ConfigError, match="task"):
        load_config(p)


def test_bad_regex(tmp_path):
    p = write(tmp_path, "rules:\n- {name: a, pattern: '(', datatype: eeg, entities: {sub: '1', task: t}}\n")
    with pytest.raises(ConfigError, match="invalid regex"):
        load_config(p)


def test_template_refers_to_missing_group(tmp_path):
    p = write(tmp_path, "rules:\n- {name: a, pattern: x, datatype: eeg, entities: {sub: '{s}', task: t}}\n")
    with pytest.raises(ConfigError, match="group 's'"):
        load_config(p)


def test_bad_datatype(tmp_path):
    p = write(tmp_path, "rules:\n- {name: a, pattern: x, datatype: foo, entities: {sub: '1', task: t}}\n")
    with pytest.raises(ConfigError, match="datatype"):
        load_config(p)


def test_malformed_file(tmp_path):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, "- just\n- a list\n"))


def test_participants_and_event_names_parsed(config_path):
    cfg = load_config(config_path)
    assert cfg.participants["01"] == {"age": 30, "sex": "F"}
    assert cfg.event_names == {"stim": 1, "resp": 2}
