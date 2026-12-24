"""Compare the output with DXF files that AutoCAD saved from the same drawings."""
from collections import Counter

import ezdxf
import pytest

from dwg2dxf import ConversionError, ConversionWarning, convert, verify_dxf

VERSIONS = {
    "AC1015": "R2000",
    "AC1018": "R2004",
    "AC1021": "R2007",
    "AC1024": "R2010",
    "AC1027": "R2013",
    "AC1032": "R2018",
}

POINTS = {
    "LINE": ("start", "end"),
    "CIRCLE": ("center",),
    "ARC": ("center",),
    "INSERT": ("insert",),
    "TEXT": ("insert",),
    "MTEXT": ("insert",),
    "DIMENSION": ("defpoint",),
}


def contents(doc):
    """Entity counts of every layout by name, and of the block definitions.

    Block names are left out: AutoCAD gives one unused block a new name in the
    older versions.
    """
    layouts = {x.name: Counter(e.dxftype() for e in x) for x in doc.layouts}
    blocks = Counter(
        frozenset(Counter(e.dxftype() for e in block).items())
        for block in doc.blocks
        if not block.is_any_layout
    )
    return layouts, blocks


def placed(doc):
    """Layer, position and text of the entities that people measure and read."""
    found = Counter()
    for block in doc.blocks:
        for entity in block.query(" ".join(POINTS)):
            kind = entity.dxftype()
            points = tuple(
                tuple(round(c, 6) for c in entity.dxf.get(name))
                for name in POINTS[kind]
            )
            text = {
                "TEXT": lambda e: e.dxf.text,
                "MTEXT": lambda e: e.text,
                "DIMENSION": lambda e: round(e.dxf.get("actual_measurement", 0), 6),
            }.get(kind, lambda e: None)(entity)
            found[kind, entity.dxf.layer, points, text] += 1
    return found


@pytest.mark.parametrize("tag", VERSIONS)
def test_same_content_as_autocad(corpus, tmp_path, tag):
    ours = ezdxf.readfile(convert(corpus / f"sample_{tag}.dwg", tmp_path / "out.dxf"))
    reference = ezdxf.readfile(corpus / f"sample_{tag}_ascii.dxf")
    assert ours.dxfversion == tag
    assert not ours.audit().errors
    assert contents(ours) == contents(reference)
    assert placed(ours) == placed(reference)
    assert {x.dxf.name for x in ours.layers} == {x.dxf.name for x in reference.layers}


@pytest.mark.parametrize("version", VERSIONS.values())
def test_every_older_version_keeps_all_entities(corpus, tmp_path, version):
    src = corpus / "sample_AC1032.dwg"
    native = verify_dxf(convert(src, tmp_path / "native.dxf"))
    older = verify_dxf(convert(src, tmp_path / "older.dxf", version=version))
    assert VERSIONS[older["version"]] == version
    assert older["entities"] == native["entities"]


def test_newer_version_than_the_drawing_is_refused(corpus, tmp_path):
    with pytest.raises(ConversionError, match="R2000 drawing cannot be written as R2018"):
        convert(corpus / "sample_AC1015.dwg", tmp_path / "out.dxf", version="R2018")


def test_r14(corpus, tmp_path):
    report = verify_dxf(convert(corpus / "sample_AC1014.dwg", tmp_path / "out.dxf"))
    assert report["verified"]
    assert report["entities"]["TEXT"] > 0


def test_r12_warns_about_missing_content(corpus, tmp_path):
    with pytest.warns(ConversionWarning, match="R12 drawings can lose blocks"):
        convert(corpus / "sample_AC1009.dwg", tmp_path / "out.dxf")
