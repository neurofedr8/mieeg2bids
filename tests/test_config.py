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


def rule(regex, extra=""):
    return f"rules:\n- {{name: a, datatype: eeg, regex: '{regex}'{extra}}}\n"


def test_unknown_group(tmp_path):
    p = write(tmp_path, rule("(?P<subject>a)(?P<task>b)(?P<acq>c)"))
    with pytest.raises(ConfigError, match=r"unknown capture group.*acq"):
        load_config(p)


@pytest.mark.parametrize("missing", ["subject", "task"])
def test_missing_required_group(tmp_path, missing):
    groups = {"subject": "(?P<subject>a)", "task": "(?P<task>b)"}
    groups.pop(missing)
    p = write(tmp_path, rule("".join(groups.values())))
    with pytest.raises(ConfigError, match=f"rule 'a': regex lacks the '{missing}' group"):
        load_config(p)


def test_bad_regex(tmp_path):
    with pytest.raises(ConfigError, match="rule 'a': invalid regex"):
        load_config(write(tmp_path, rule("(")))


def test_bad_datatype(tmp_path):
    p = write(tmp_path, "rules:\n- {name: a, datatype: foo}\n")
    with pytest.raises(ConfigError, match="datatype"):
        load_config(p)


def test_old_template_fields_rejected(tmp_path):
    p = write(tmp_path, "rules:\n- {name: a, datatype: eeg, pattern: x, entities: {sub: '1'}}\n")
    with pytest.raises(ConfigError, match="Extra inputs"):
        load_config(p)


REGEX = r"^S(?P<subject>\d+)_(?P<task>[a-z]+)"


def test_example_passes(tmp_path):
    ex = ", examples: [{file: S01_rest.fif, entities: {subject: '01', task: rest}}]"
    assert load_config(write(tmp_path, rule(REGEX, ex))).rules[0].examples


def test_example_mismatch_shows_expected_and_actual(tmp_path):
    ex = ", examples: [{file: S01_rest.fif, entities: {subject: '02', task: rest}}]"
    with pytest.raises(ConfigError, match=r"expected \{'sub': '02'.*\{'sub': '01'"):
        load_config(write(tmp_path, rule(REGEX, ex)))


def test_example_that_does_not_match(tmp_path):
    ex = ", examples: [{file: other.fif, entities: {subject: '01', task: rest}}]"
    with pytest.raises(ConfigError, match="no match"):
        load_config(write(tmp_path, rule(REGEX, ex)))


def test_example_unknown_entity(tmp_path):
    ex = ", examples: [{file: S01_rest.fif, entities: {foo: '01'}}]"
    with pytest.raises(ConfigError, match="unknown entity"):
        load_config(write(tmp_path, rule(REGEX, ex)))


def test_malformed_file(tmp_path):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, "- just\n- a list\n"))


def test_participants_and_event_names_parsed(config_path):
    cfg = load_config(config_path)
    assert cfg.participants["01"] == {"age": 30, "sex": "F"}
    assert cfg.event_names == {"stim": 1, "resp": 2}
