"""Runs the LibreDWG command-line program as a separate process."""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path

from . import __path__ as _PACKAGE_DIRS

ENGINE_ENV = "DWG2DXF_ENGINE"

# Release names by the version tag that opens every DWG file.
DWG_VERSIONS = {
    "MC0.0": "R1.1",
    "AC1.2": "R1.2",
    "AC1.3": "R1.3",
    "AC1.40": "R1.4",
    "AC1.50": "R2.0",
    "AC2.10": "R2.10",
    "AC2.21": "R2.21",
    "AC2.22": "R2.22",
    "AC1001": "R2.4",
    "AC1002": "R2.5",
    "AC1003": "R2.6",
    "AC1004": "R9",
    "AC1006": "R10",
    "AC1009": "R12",
    "AC1012": "R13",
    "AC1014": "R14",
    "AC1015": "R2000",
    "AC1018": "R2004",
    "AC1021": "R2007",
    "AC1024": "R2010",
    "AC1027": "R2013",
    "AC1032": "R2018",
}

# DXF versions that can be requested, oldest first.
DXF_VERSIONS = ("R2000", "R2004", "R2007", "R2010", "R2013", "R2018")

# The entries of a DICTIONARY object, up to the next object in the file.
_DICTIONARY = re.compile(
    rb"^AcDbDictionary\r?\n(?:(?! *0\r?\n).*\n.*\n)*", re.MULTILINE
)
_NULL_ENTRY = re.compile(rb"^ *3\r?\n\r?\n *3[56]0\r?\n0\r?\n", re.MULTILINE)


class ConversionError(RuntimeError):
    """Raised when a drawing cannot be converted."""


class ConversionWarning(UserWarning):
    """Issued when a drawing was converted but content may be missing."""


def find_engine() -> Path:
    """Return the path of the LibreDWG ``dwg2dxf`` program."""
    override = os.environ.get(ENGINE_ENV)
    if override:
        path = Path(override)
        if not path.is_file():
            raise ConversionError(f"{ENGINE_ENV} points to a missing file: {override}")
        return path.absolute()
    name = "dwg2dxf.exe" if os.name == "nt" else "dwg2dxf"
    for folder in _PACKAGE_DIRS:
        bundled = Path(folder).resolve() / "_engine" / name
        if bundled.is_file():
            return bundled
    raise ConversionError(
        "The LibreDWG engine is missing from this installation. Reinstall the "
        f"package, or set {ENGINE_ENV} to the path of LibreDWG's dwg2dxf program."
    )


def engine_version() -> str:
    """Return the version line of the engine, for example ``LibreDWG 0.15``."""
    engine = str(find_engine())
    for flag in ("--version", "-i"):  # builds without getopt_long only know -i
        proc = subprocess.run([engine, flag], capture_output=True, text=True)
        match = re.search(r"^dwg2dxf (\d\S*)", proc.stdout, re.MULTILINE)
        if match:
            return f"LibreDWG {match.group(1)}"
    raise ConversionError(f"{engine} does not report a LibreDWG version")


def read_dwg_version(path: Path) -> str:
    """Return the release name of a DWG file, such as ``R2018``."""
    with open(path, "rb") as fh:
        head = fh.read(32)
    tag = head[:6].rstrip(b"\0").decode("ascii", "replace")
    if tag in DWG_VERSIONS:
        return DWG_VERSIONS[tag]
    words = head.split()
    if (
        head.startswith(b"AutoCAD Binary DXF")
        or words[:2] == [b"0", b"SECTION"]
        or words[:1] == [b"999"]
    ):
        raise ConversionError("This is already a DXF file, not a DWG")
    if head.startswith(b"version https://git-lfs"):
        raise ConversionError("This is a Git LFS pointer, not a DWG; run 'git lfs pull'")
    if tag.startswith("AC10"):
        raise ConversionError(f"Unsupported DWG version: {tag}")
    raise ConversionError("Not a DWG file")


def check_target(source_version: str, target: str) -> None:
    """Reject DXF versions the engine cannot write from this drawing."""
    if target not in DXF_VERSIONS:
        raise ConversionError(
            f"Unknown DXF version: {target} (choose from {', '.join(DXF_VERSIONS)})"
        )
    writable = (
        DXF_VERSIONS[: DXF_VERSIONS.index(source_version) + 1]
        if source_version in DXF_VERSIONS
        else ()
    )
    if target not in writable:
        choices = f"use {' or '.join(writable)}, or " if writable else ""
        raise ConversionError(
            f"A {source_version} drawing cannot be written as {target} DXF; "
            f"{choices}leave the version out to keep the drawing's own"
        )


def run_engine(
    src: Path, dst: Path, *, target: str | None = None, timeout: float | None = None
) -> None:
    """Convert ``src`` to ``dst``. ``dst`` appears only after a complete run."""
    engine = find_engine()
    with tempfile.TemporaryDirectory(prefix=".dwg2dxf-", dir=dst.parent) as tmp:
        source = str(src.absolute())
        if os.name == "nt":
            # The engine opens files through the ANSI code page on Windows, so it
            # gets a plain relative name whatever the drawing is called.
            source = "input.dwg"
            shutil.copyfile(src, Path(tmp) / source)
        cmd = [str(engine), "-v0"]
        if target:
            cmd += ["-a", target.lower()]
        cmd += ["-o", "output.dxf", source]
        try:
            proc = subprocess.run(
                cmd,
                cwd=tmp,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise ConversionError(f"Gave up after {timeout:g} seconds") from exc
        except OSError as exc:
            raise ConversionError(f"Could not start the engine: {exc}") from exc

        output = Path(tmp) / "output.dxf"
        if proc.returncode != 0:
            raise ConversionError(_failure_reason(proc))
        if not output.is_file() or not _is_complete(output):
            raise ConversionError("The engine stopped before the DXF was complete")
        _drop_null_entries(output)
        os.replace(output, dst)


def _failure_reason(proc: subprocess.CompletedProcess) -> str:
    if proc.returncode < 0:
        try:
            name = signal.Signals(-proc.returncode).name
        except ValueError:
            name = f"signal {-proc.returncode}"
        return f"The engine crashed ({name})"
    lines = proc.stderr.decode("utf-8", "replace").strip().splitlines()
    detail = f": {lines[-1]}" if lines else ""
    return f"LibreDWG could not convert this drawing{detail}"


def _drop_null_entries(path: Path) -> None:
    """Remove dictionary entries that have neither a name nor a target.

    Some drawings carry them, and DXF readers reject the whole file over one.
    """
    data = path.read_bytes()
    cleaned = _DICTIONARY.sub(lambda m: _NULL_ENTRY.sub(b"", m[0]), data)
    if len(cleaned) != len(data):
        path.write_bytes(cleaned)


def _is_complete(path: Path) -> bool:
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        fh.seek(max(0, fh.tell() - 64))
        return fh.read().split()[-1:] == [b"EOF"]
