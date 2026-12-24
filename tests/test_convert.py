import os
import sys

import ezdxf
import pytest

from dwg2dxf import ConversionError, convert, engine_version, verify_dxf
from dwg2dxf.engine import _drop_null_entries, find_engine


def texts(doc):
    return {
        entity.text if entity.dxftype() == "MTEXT" else entity.dxf.text
        for layout in doc.layouts
        for entity in layout.query("TEXT MTEXT")
    }


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_engine_needs_no_visual_cpp_runtime():
    assert b"vcruntime140" not in find_engine().read_bytes().lower()


def test_engine_runs():
    assert engine_version().startswith("LibreDWG 0.")


def test_keeps_text_dimensions_hatches_and_layouts(sample, tmp_path):
    out = convert(sample, tmp_path / "sample.dxf")
    doc = ezdxf.readfile(out)
    assert doc.dxfversion == "AC1032"
    assert not doc.audit().errors
    assert "This is a basic text sample" in texts(doc)
    assert {"Model", "Layout1", "dimensions", "hatch"} <= set(doc.layout_names())
    counts = verify_dxf(out)["entities"]
    assert counts["TEXT"] == 21
    assert counts["HATCH"] == 14
    assert counts["DIMENSION"] > 0
    assert counts["LWPOLYLINE"] == 22


def test_keeps_blocks(blocks, tmp_path):
    doc = ezdxf.readfile(convert(blocks, tmp_path / "blocks.dxf"))
    inserts = doc.modelspace().query("INSERT")
    assert len(inserts) == 4
    for insert in inserts:
        assert len(doc.blocks[insert.dxf.name]) > 0


def test_default_output_is_next_to_the_input(sample, place, tmp_path):
    src = place(sample, "plan.dwg")
    assert convert(src) == tmp_path / "plan.dxf"
    assert (tmp_path / "plan.dxf").stat().st_size > 0


def test_output_folder(sample, tmp_path):
    assert convert(sample, tmp_path) == tmp_path / "sample.dxf"


@pytest.mark.parametrize("name", ["şantiye planı.dwg", "图纸.dwg", "a [1] 100%.dwg"])
def test_unusual_file_names(sample, place, tmp_path, name):
    src = place(sample, f"İlçe Çizimleri/{name}")
    out = convert(src, tmp_path / "çıktı" / "sonuç ğ.dxf")
    assert verify_dxf(out)["entities"]["TEXT"] == 21


@pytest.mark.parametrize(
    "version, tag",
    [("R2000", "AC1015"), ("r2010", "AC1024"), ("R2018", "AC1032")],
)
def test_older_dxf_versions(sample, tmp_path, version, tag):
    report = verify_dxf(convert(sample, tmp_path / "out.dxf", version=version))
    assert report["version"] == tag
    assert report["entities"]["TEXT"] == 21


def test_unknown_dxf_version(sample, tmp_path):
    with pytest.raises(ConversionError, match="Unknown DXF version"):
        convert(sample, tmp_path / "out.dxf", version="R12")


def test_existing_output_is_kept_unless_forced(sample, tmp_path):
    out = tmp_path / "sample.dxf"
    out.write_text("mine")
    convert(sample, out)
    assert out.read_text() == "mine"
    convert(sample, out, force=True)
    assert verify_dxf(out)["verified"]


def test_missing_input(tmp_path):
    with pytest.raises(ConversionError, match="Input file not found"):
        convert(tmp_path / "nope.dwg")


@pytest.mark.parametrize(
    "content, message",
    [
        (b"", "Not a DWG file"),
        (b"%PDF-1.7 something else entirely", "Not a DWG file"),
        (b"  0\r\nSECTION\r\n  2\r\nHEADER\r\n", "already a DXF"),
        (b"AutoCAD Binary DXF\r\n\x1a\x00", "already a DXF"),
        (b"version https://git-lfs.github.com/spec/v1\n", "Git LFS pointer"),
        (b"AC1099" + b"\0" * 64, "Unsupported DWG version: AC1099"),
    ],
)
def test_wrong_input_is_named(tmp_path, content, message):
    src = tmp_path / "bad.dwg"
    src.write_bytes(content)
    with pytest.raises(ConversionError, match=message):
        convert(src)
    assert os.listdir(tmp_path) == ["bad.dwg"]


def test_damaged_drawing_leaves_no_output(sample, tmp_path):
    src = tmp_path / "cut.dwg"
    src.write_bytes(sample.read_bytes()[:20000])
    with pytest.raises(ConversionError):
        convert(src)
    assert os.listdir(tmp_path) == ["cut.dwg"]


def test_failed_overwrite_keeps_the_old_output(tmp_path):
    src = tmp_path / "bad.dwg"
    src.write_bytes(b"not a drawing")
    out = tmp_path / "bad.dxf"
    out.write_text("previous result")
    with pytest.raises(ConversionError):
        convert(src, force=True)
    assert out.read_text() == "previous result"


def test_input_is_never_overwritten(sample, place):
    src = place(sample, "drawing.dwg")
    with pytest.raises(ConversionError, match="overwrite the input"):
        convert(src, src, force=True)
    assert src.read_bytes() == sample.read_bytes()


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell script as engine")
@pytest.mark.parametrize(
    "script, message",
    [
        ("sleep 30", "Gave up after"),
        ("kill -SEGV $$", r"crashed \(SIGSEGV\)"),
        ("printf 'half a file' > output.dxf", "before the DXF was complete"),
        ("echo boom >&2; exit 3", "boom"),
    ],
)
def test_engine_failures(sample, tmp_path, monkeypatch, script, message):
    engine = tmp_path / "engine"
    engine.write_text(f"#!/bin/sh\n{script}\n")
    engine.chmod(0o755)
    monkeypatch.setenv("DWG2DXF_ENGINE", str(engine))
    out = tmp_path / "out" / "sample.dxf"
    with pytest.raises(ConversionError, match=message):
        convert(sample, out, timeout=1)
    assert os.listdir(out.parent) == []


def test_missing_engine(sample, tmp_path, monkeypatch):
    monkeypatch.setenv("DWG2DXF_ENGINE", str(tmp_path / "gone"))
    with pytest.raises(ConversionError, match="DWG2DXF_ENGINE"):
        convert(sample, tmp_path / "out.dxf")


def test_null_dictionary_entries_are_dropped(tmp_path):
    keep = b"  3\r\nACAD_GROUP\r\n350\r\nD\r\n"
    null = b"  3\r\n\r\n350\r\n0\r\n"
    head = b"  0\r\nDICTIONARY\r\n  5\r\nC\r\n100\r\nAcDbDictionary\r\n281\r\n     1\r\n"
    record = b"  0\r\nXRECORD\r\n100\r\nAcDbXrecord\r\n" + null
    path = tmp_path / "x.dxf"
    path.write_bytes(head + null + keep + null + record)
    _drop_null_entries(path)
    assert path.read_bytes() == head + keep + record
