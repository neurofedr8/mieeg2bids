"""The example configuration shipped in examples/ must run end to end on a matching tree."""

import warnings
from pathlib import Path

from cerca_fixture import write_cerca
from conftest import make_raw
from mieeg2bids.cli import main

EXAMPLE = Path(__file__).parent.parent / "examples" / "config.yaml"


def test_example_config_runs_on_documented_layout(tmp_path, capsys):
    src = tmp_path / "src"
    for folder, kind in (("eeg", "eeg"), ("ieeg", "ieeg"), ("meg", "meg")):
        (src / folder).mkdir(parents=True)
        make_raw(kind).save(src / folder / "S01_rest_raw.fif")
    write_cerca(src / "cerca" / "S02_rest")
    out = tmp_path / "bids"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert main(["convert", str(src), str(out), "-c", str(EXAMPLE), "--dry-run"]) == 0
        assert main(["convert", str(src), str(out), "-c", str(EXAMPLE)]) == 0
    assert (out / "sub-01/eeg/sub-01_task-rest_eeg.json").exists()
    assert (out / "sub-01/ieeg/sub-01_task-rest_ieeg.json").exists()
    assert (out / "sub-01/meg/sub-01_task-rest_meg.fif").exists()
    assert (out / "sub-02/meg/sub-02_task-rest_meg.fif").exists()
    assert "unmapped" not in capsys.readouterr().out
