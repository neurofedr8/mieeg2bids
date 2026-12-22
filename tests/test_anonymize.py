import datetime as dt
import json
import struct

import mne
import pytest

from conftest import make_raw
from mieeg2bids import convert as convert_module
from mieeg2bids.cli import main

DATE = dt.datetime(2020, 3, 14, 9, 30, tzinfo=dt.UTC)
DAYSBACK = "40000"
# ISO, BrainVision, and the forms used in EDF/BDF headers
DATES = tuple(
    DATE.strftime(f).encode() for f in ("%Y-%m-%d", "%Y%m%d", "%d.%m.%y", "%d.%m.%Y")
) + (b"14-MAR-2020",)
SECRETS = (b"Doe", b"Jane", b"HIS123", *DATES)


def identified_raw(kind="eeg"):
    raw = make_raw(kind)
    raw.set_meas_date(DATE)
    raw.info["subject_info"] = {"his_id": "HIS123", "first_name": "Jane", "last_name": "Doe"}
    return raw


def convert(src, out, *extra):
    return main(["convert", str(src), str(out), "--regex",
                 r"^S(?P<subject>\d+)_(?P<task>[a-z]+)_", *extra])


@pytest.fixture(params=["fif", "vhdr", "edf", "bdf", "meg.fif"])
def source(request, tmp_path):
    src = tmp_path / "source"
    src.mkdir()
    write_source(src, request.param)
    return src


def write_source(src, fmt, task="rest"):
    kind, _, ext = fmt.rpartition(".")
    src.mkdir(exist_ok=True)
    path = src / f"S01_{task}_JaneDoe_raw.{ext}"
    if ext == "fif":
        identified_raw(kind or "eeg").save(path)
    else:
        pytest.importorskip("pybv" if ext == "vhdr" else "edfio")
        mne.export.export_raw(path, identified_raw())


def fif_timestamps(path):
    """Kinds of the FIF tags, signal buffers aside, holding a time near the measurement date."""
    data, pos, found = path.read_bytes(), 0, []
    while pos + 16 <= len(data):
        kind, _, size, _ = struct.unpack(">iiii", data[pos:pos + 16])
        value = data[pos + 16:pos + 16 + size]
        if kind != mne.io.constants.FIFF.FIFF_DATA_BUFFER and any(
            abs(struct.unpack(">i", value[i:i + 4])[0] - DATE.timestamp()) < 86400
            for i in range(len(value) - 3)
        ):
            found.append(kind)
        pos += 16 + size
    return found


def leaks(out):
    files = [p for p in out.rglob("*") if p.is_file()]
    return [(p.name, s) for p in files
            for s in SECRETS if s in p.read_bytes() or s.decode() in p.name] + [
        (p.name, kind) for p in files if p.suffix == ".fif" for kind in fif_timestamps(p)
    ]


def test_anonymize_removes_identifiers(source, tmp_path):
    out = tmp_path / "bids"
    assert convert(source, out, "--anonymize", DAYSBACK) == 0
    assert leaks(out) == []
    scans = next(out.rglob("*_scans.tsv")).read_text()
    assert str((DATE - dt.timedelta(days=int(DAYSBACK))).date()) in scans


def test_anonymized_rerun_skips(source, tmp_path, capsys):
    out = tmp_path / "bids"
    convert(source, out, "--anonymize", DAYSBACK)
    capsys.readouterr()
    assert convert(source, out, "--anonymize", DAYSBACK) == 0
    assert "1 skipped" in capsys.readouterr().out


def test_identified_output_is_not_silently_kept(source, tmp_path, capsys):
    out = tmp_path / "bids"
    convert(source, out)
    capsys.readouterr()
    assert convert(source, out, "--anonymize", DAYSBACK) == 1
    assert "use --overwrite" in capsys.readouterr().out
    assert convert(source, out, "--anonymize", DAYSBACK, "--overwrite") == 0
    manifest = json.loads((out / ".mieeg2bids" / "manifest.json").read_text())
    assert "JaneDoe" not in json.dumps(manifest)


def test_small_daysback_is_reported(source, tmp_path, capsys):
    assert convert(source, tmp_path / "bids", "--anonymize", "10") == 0
    assert "use a larger DAYSBACK" in capsys.readouterr().out


@pytest.mark.parametrize("value", ["0", "-3", "abc"])
def test_invalid_daysback(value, tmp_path):
    with pytest.raises(SystemExit):
        convert(tmp_path, tmp_path / "bids", f"--anonymize={value}")


def test_leak_check_detects_identified_output(source, tmp_path):
    out = tmp_path / "bids"
    convert(source, out)
    assert any(found in DATES or isinstance(found, int) for _, found in leaks(out))
    if list(out.rglob("*.fif")):
        assert fif_timestamps(next(out.rglob("*.fif")))


def test_overwrite_with_another_format_leaves_no_date(tmp_path):
    out = tmp_path / "bids"
    write_source(tmp_path / "edf", "edf")
    write_source(tmp_path / "vhdr", "vhdr")
    convert(tmp_path / "edf", out)
    assert convert(tmp_path / "vhdr", out, "--anonymize", DAYSBACK, "--overwrite") == 0
    assert leaks(out) == []
    assert not list(out.rglob("*.edf"))
    assert ".edf" not in next(out.rglob("*_scans.tsv")).read_text()
    assert not list(out.glob(".held-*"))


def test_overwrite_keeps_other_recordings(tmp_path):
    out = tmp_path / "bids"
    write_source(tmp_path / "both", "edf")
    write_source(tmp_path / "both", "edf", task="other")
    write_source(tmp_path / "one", "vhdr")
    convert(tmp_path / "both", out)
    other = next(out.rglob("*task-other_eeg.edf"))
    content = other.read_bytes()
    assert convert(tmp_path / "one", out, "--anonymize", DAYSBACK, "--overwrite") == 0
    assert other.read_bytes() == content
    assert other.name in next(out.rglob("*_scans.tsv")).read_text()


def test_failed_overwrite_keeps_earlier_output(tmp_path, monkeypatch):
    out = tmp_path / "bids"
    write_source(tmp_path / "edf", "edf")
    convert(tmp_path / "edf", out)
    before = {p: p.read_bytes() for p in out.rglob("sub-*") if p.is_file()}

    def fail(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(convert_module, "write_raw_bids", fail)
    assert convert(tmp_path / "edf", out, "--anonymize", DAYSBACK, "--overwrite") == 1
    assert {p: p.read_bytes() for p in before} == before
    assert not list(out.glob(".held-*"))
