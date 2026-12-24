# Changelog

## 0.2.0

- Conversion runs on LibreDWG 0.15, which is part of the package. Aspose.CAD and
  its evaluation watermark are gone.
- The DXF keeps text, blocks, dimensions, hatches, layers, colors and layouts,
  and has the DWG's own version instead of R12.
- New options: `--dxf-version`, `--jobs`, `--timeout`, `--version`.
- `-r` keeps the folder structure in the output folder. Drawings with the same
  name in different folders are all converted.
- A failed `--verify` and a missing input file give exit code 2.
- DXF files, Git LFS pointers and damaged files with a `.dwg` name are reported
  as such, and a failed conversion leaves no partial output.
- Wheels for Linux, macOS and Windows, and a Docker image.
- Python 3.9 is the oldest supported version.

## 0.1.0

- First version.
