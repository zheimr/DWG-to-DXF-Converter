import importlib.util

import pytest

from dwg2dxf.cli import main


def test_single_file(sample, tmp_path, capsys):
    out = tmp_path / "x.dxf"
    assert main([str(sample), "-o", str(out), "--verify"]) == 0
    printed = capsys.readouterr().out
    assert "1 converted, 0 skipped, 0 failed" in printed
    assert "21 TEXT" in printed


def test_folder_recursion(sample, blocks, place, tmp_path):
    place(sample, "in/plan.dwg")
    place(blocks, "in/deep/er/plan.DWG")
    out = tmp_path / "flat"
    assert main([str(tmp_path / "in"), "-o", str(out), "-q"]) == 0
    assert [p.name for p in out.rglob("*.dxf")] == ["plan.dxf"]
    out = tmp_path / "tree"
    assert main([str(tmp_path / "in"), "-r", "-o", str(out), "-q", "-j2"]) == 0
    assert (out / "plan.dxf").is_file() and (out / "deep/er/plan.dxf").is_file()


def test_glob(sample, place, tmp_path):
    place(sample, "in/site_1.dwg")
    place(sample, "in/site_2.dwg")
    place(sample, "in/other.dwg")
    out = tmp_path / "out"
    assert main([str(tmp_path / "in" / "site_*"), "-o", str(out), "-q"]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["site_1.dxf", "site_2.dxf"]


def test_second_run_skips(sample, place, tmp_path, capsys):
    src = place(sample, "a.dwg")
    assert main([str(src)]) == 0
    assert main([str(src)]) == 0
    assert "0 converted, 1 skipped, 0 failed" in capsys.readouterr().out


def test_nothing_to_convert(tmp_path, capsys):
    assert main([str(tmp_path)]) == 1
    assert "no .dwg files found" in capsys.readouterr().err


def test_failure_exit_code(sample, place, tmp_path, capsys):
    place(sample, "in/good.dwg")
    (tmp_path / "in" / "bad.dwg").write_bytes(b"not a drawing")
    assert main([str(tmp_path / "in"), "-q"]) == 2
    assert "bad.dwg: Not a DWG file" in capsys.readouterr().err
    assert (tmp_path / "in" / "good.dxf").is_file()


def test_missing_input_is_an_error_even_when_others_convert(sample, tmp_path, capsys):
    out = tmp_path / "out"
    assert main([str(sample), "missing.dwg", "-o", str(out), "-q"]) == 2
    assert "no such file, folder, or match: missing.dwg" in capsys.readouterr().err
    assert (out / "sample.dxf").is_file()


def test_verify_failure_exit_code(sample, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        "dwg2dxf.cli.verify_dxf", lambda path: {"verified": False, "error": "broken"}
    )
    assert main([str(sample), "-o", str(tmp_path / "x.dxf"), "--verify"]) == 2
    assert "cannot be read back: broken" in capsys.readouterr().err


def test_verify_needs_ezdxf(sample, monkeypatch, capsys):
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    with pytest.raises(SystemExit) as exit_info:
        main([str(sample), "--verify"])
    assert exit_info.value.code == 2
    assert "pip install ezdxf" in capsys.readouterr().err


@pytest.mark.parametrize("timeout", ["0", "-1", "nan", "inf"])
def test_reject_invalid_timeout(timeout, capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["plan.dwg", "--timeout", timeout])
    assert exit_info.value.code == 2
    assert "--timeout" in capsys.readouterr().err


def test_version(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert "LibreDWG 0." in capsys.readouterr().out
