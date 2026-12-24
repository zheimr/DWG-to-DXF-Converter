import pytest

from dwg2dxf import batch_convert, verify_dxf


def outputs(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.dxf"))


def test_same_name_in_different_folders(sample, blocks, place, tmp_path):
    a = place(sample, "in/north/plan.dwg")
    b = place(blocks, "in/south/plan.dwg")
    out = tmp_path / "out"
    result = batch_convert([a, b], out, verbose=False)
    assert outputs(out) == ["north/plan.dxf", "south/plan.dxf"]
    assert len(result["ok"]) == 2
    assert not result["skipped"] and not result["failed"]
    assert verify_dxf(out / "north/plan.dxf")["entities"]["TEXT"] == 21
    assert verify_dxf(out / "south/plan.dxf")["entities"] == {"INSERT": 4}


def test_different_names_go_directly_into_the_folder(sample, blocks, place, tmp_path):
    files = [place(sample, "in/x/a.dwg"), place(blocks, "in/y/b.dwg")]
    batch_convert(files, tmp_path / "out", verbose=False)
    assert outputs(tmp_path / "out") == ["a.dxf", "b.dxf"]


def test_base_dir_keeps_the_folder_structure(sample, place, tmp_path):
    src = place(sample, "in/x/y/a.dwg")
    batch_convert([src], tmp_path / "out", base_dir=tmp_path / "in", verbose=False)
    assert outputs(tmp_path / "out") == ["x/y/a.dxf"]


def test_two_drawings_never_share_an_output(sample, blocks, place, tmp_path):
    first = place(sample, "in/plan.dwg")
    second = place(blocks, "in/plan.v2.dwg")
    clash = place(blocks, "in/PLAN.DWG.dwg")
    result = batch_convert([first, second, clash], tmp_path / "out", verbose=False)
    assert len(result["ok"]) == len(set(result["ok"])) == 3


def test_failures_do_not_stop_the_batch(sample, place, tmp_path):
    good = place(sample, "good.dwg")
    bad = tmp_path / "bad.dwg"
    bad.write_bytes(b"not a drawing")
    result = batch_convert([bad, good], tmp_path / "out", verbose=False)
    assert outputs(tmp_path / "out") == ["good.dxf"]
    assert result["failed"] == [{"src": str(bad), "error": "Not a DWG file"}]


@pytest.mark.parametrize("jobs", [1, 4])
def test_parallel_runs_give_the_same_files(sample, place, tmp_path, jobs):
    files = [place(sample, f"in/{i}.dwg") for i in range(8)]
    result = batch_convert(files, tmp_path / "out", jobs=jobs, verbose=False)
    assert [r.rsplit("/", 1)[-1].rsplit("\\", 1)[-1] for r in result["ok"]] == [
        f"{i}.dxf" for i in range(8)
    ]
    assert len({(tmp_path / "out" / f"{i}.dxf").read_bytes() for i in range(8)}) == 1
