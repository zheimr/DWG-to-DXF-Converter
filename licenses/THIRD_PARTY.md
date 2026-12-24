# Third-party software

## LibreDWG 0.15

The wheels and the Docker image of this project contain the program `dwg2dxf`
of [LibreDWG](https://www.gnu.org/software/libredwg/), built from unmodified
source.

- Copyright (C) 2009-2026 Free Software Foundation, Inc.
- License: GNU General Public License, version 3 or later
  ([GPL-3.0.txt](GPL-3.0.txt)). LibreDWG comes with no warranty.
- Source: <https://github.com/LibreDWG/libredwg/archive/refs/tags/0.15.tar.gz>
  (SHA-256 `b12779ba77c4fd39603257f3913a84a39f66997fac4e8b057e457b50f429aa50`).
  The same archive is attached to each release of this project.
- Build instructions: [`CMakeLists.txt`](https://github.com/zheimr/DWG-to-DXF-Converter/blob/main/CMakeLists.txt)
  of this project.

The Python code in this project is under the [MIT license](https://github.com/zheimr/DWG-to-DXF-Converter/blob/main/LICENSE).
It starts LibreDWG as a separate program and does not link to it. If you pass
on a wheel or an image, the GPL applies to the LibreDWG program inside it.
