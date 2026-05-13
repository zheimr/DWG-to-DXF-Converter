"""Smoke tests — require a sample DWG file in tests/fixtures/."""
from pathlib import Path
import pytest

from dwg2dxf import convert, batch_convert, ConversionError
from dwg2dxf.converter import verify_dxf


FIXTURES = Path(__file__).parent / "fixtures"


def test_missing_input(tmp_path):
    with pytest.raises(ConversionError, match="Input file not found"):
        convert(tmp_path / "nope.dwg")


@pytest.mark.skipif(
    not (FIXTURES / "sample.dwg").exists(),
    reason="No sample.dwg in tests/fixtures/",
)
def test_convert_sample(tmp_path):
    out = convert(FIXTURES / "sample.dwg", tmp_path / "sample.dxf")
    assert out.exists()
    assert out.stat().st_size > 0
    report = verify_dxf(out)
    assert report["verified"], report


@pytest.mark.skipif(
    not (FIXTURES / "sample.dwg").exists(),
    reason="No sample.dwg in tests/fixtures/",
)
def test_skip_existing(tmp_path):
    out = tmp_path / "sample.dxf"
    out.write_text("placeholder")
    original = out.stat().st_mtime
    convert(FIXTURES / "sample.dwg", out)  # should skip without --force
    assert out.read_text() == "placeholder"
