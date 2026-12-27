# DWG to DXF Converter

[![CI](https://github.com/zheimr/DWG-to-DXF-Converter/actions/workflows/ci.yml/badge.svg)](https://github.com/zheimr/DWG-to-DXF-Converter/actions/workflows/ci.yml)

Convert AutoCAD `.dwg` drawings to `.dxf` from the command line or from Python,
on Linux, macOS and Windows. No AutoCAD, no license key, no watermark.

```bash
pip install dwg2dxf --no-index --find-links https://github.com/zheimr/DWG-to-DXF-Converter/releases/expanded_assets/v0.2.0
dwg2dxf drawing.dwg
```

Text, blocks, dimensions, hatches, layers and layouts stay what they are, so
`ezdxf`, QGIS and other DXF readers can work with them.

![The same drawing converted with version 0.1.0 and version 0.2.0](docs/before-after.png)

*The same [test drawing](tests/fixtures/README.md), converted with 0.1.0
(Aspose.CAD, evaluation mode) and 0.2.0 (LibreDWG), drawn with ezdxf. The counts
cover all layouts.*

## Install

**pip** (Python 3.9 or newer). This takes the package for your system from the
[release page](https://github.com/zheimr/DWG-to-DXF-Converter/releases/latest):

```bash
pip install dwg2dxf --no-index --find-links https://github.com/zheimr/DWG-to-DXF-Converter/releases/expanded_assets/v0.2.0
pip install ezdxf   # only for --verify
```

The converter is inside the package, so there is nothing else to install. There
are packages for Linux and macOS on x86-64 and ARM, and for Windows on x86-64.

**Docker:**

```bash
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/data" \
  ghcr.io/zheimr/dwg-to-dxf-converter drawing.dwg
```

**From source.** This compiles LibreDWG, which needs a C compiler and takes a
few minutes:

```bash
pip install git+https://github.com/zheimr/DWG-to-DXF-Converter
```

## Use

```bash
dwg2dxf plan.dwg                          # writes plan.dxf next to it
dwg2dxf plan.dwg -o out/plan.dxf          # choose the output file
dwg2dxf drawings/ -o dxf/                 # a folder
dwg2dxf projects/ -r -o dxf/ -j 4         # with subfolders, 4 at a time
dwg2dxf "site_*.dwg" -o dxf/              # a pattern
dwg2dxf plan.dwg --dxf-version R2010      # for software that needs an older DXF
dwg2dxf plan.dwg --verify                 # read the result back and count what is in it
```

Existing DXF files are left alone unless you pass `--force`. With `-r`, the
output folder gets the same subfolders as the input, so two drawings called
`plan.dwg` never end up in one file.

The exit code is `0` when everything was converted, `1` when there was no DWG to
convert, and `2` when at least one drawing failed. A failed drawing never leaves
a half-written DXF behind.

### Python

```python
from dwg2dxf import batch_convert, convert

convert("plan.dwg", "plan.dxf")
convert("plan.dwg", "plan_2010.dxf", version="R2010", timeout=60)

result = batch_convert(["a.dwg", "b.dwg"], output_dir="dxf", jobs=4)
print(result["ok"], result["failed"], result["skipped"])
```

`convert` raises `ConversionError` with the reason when a drawing cannot be
converted.

## What was tested

**Against AutoCAD.** [One drawing saved in six DWG versions](https://github.com/DomCR/ACadSharp/tree/7a10fa3516e88af79794a40c11a3e02b3eb7f549/samples),
R2000 to R2018, comes with DXF files that AutoCAD wrote. The output has the same
entities in every layout and block, the same layers, and the same position and
text for every line, circle, arc, text, block and dimension. CI repeats
[this comparison](tests/test_corpus.py) on Linux, macOS and Windows.

**On other people's drawings.** 425 DWG files from public GitHub repositories
(floor plans, city maps, machine parts, keyboard plates; R14 to R2018) all
converted, and ezdxf could read every result. There is no AutoCAD reference for
these, so this shows that they open, not that every detail is right.

| DWG version | Result |
|---|---|
| R2000, 2004, 2007, 2010, 2013, 2018 | Same content as AutoCAD's own DXF in the test drawings |
| R13, R14 | Converted, written as R2000 DXF, small differences from AutoCAD |
| R12 and older | **Blocks and dimensions can go missing.** The tool prints a warning |

AutoCAD 2018 to 2026 all save as "R2018" DWG.

## Known limits

- Civil 3D and AutoCAD Architecture objects come out as proxy entities, which
  most programs cannot show.
- `--dxf-version` goes down to R2000 and never above the version of the drawing.
- Colors from a color book (such as RAL) lose their exact shade.
- Password-protected drawings are untested.
- This is not a DXF to DWG converter.

A drawing that converts badly is worth an
[issue](https://github.com/zheimr/DWG-to-DXF-Converter/issues). Please attach the
file if you may share it.

## Real-world use case

This was extracted from a fiber optic infrastructure GIS project where we needed
to extract manhole coordinates from 8 CAD drawings (350 MB total) of a municipal
fiber network. After conversion to
DXF, we used `ezdxf` to read polylines on `Mobese_EK ODASI_TIP 10` layer and
converted CAD coordinates to WGS84 via `pyproj`. See
[`examples/extract_from_cad.py`](examples/extract_from_cad.py).

If you have a similar GIS-from-CAD use case and want a tip: AutoCAD drawings are
usually in a local projected CRS. You'll need to find one reference point with
known WGS84 coordinates to derive the affine transformation. Once anchored, all
geometries flow.

## Development

```bash
pip install -e ".[test]"
python tests/fetch_corpus.py   # optional, 23 MB of drawings for the AutoCAD comparison
python -m pytest
```

To use another build of LibreDWG, set `DWG2DXF_ENGINE` to the path of its
`dwg2dxf` program.

## License

The Python code is under the [MIT license](LICENSE). The conversion is done by
[LibreDWG](https://www.gnu.org/software/libredwg/), a separate program that the
wheels and the Docker image contain and that is under the GNU GPL, version 3 or
later. Using the converter puts no conditions on your drawings or on code that
calls it. If you pass on the package or the image, the GPL applies to the
LibreDWG program inside. See [licenses/THIRD_PARTY.md](licenses/THIRD_PARTY.md).
