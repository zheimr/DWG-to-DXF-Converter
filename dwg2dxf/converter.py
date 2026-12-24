"""DWG to DXF conversion of single files and batches."""
from __future__ import annotations

import os
import sys
import time
import warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Iterable, NamedTuple

from .engine import (
    DXF_VERSIONS,
    ConversionError,
    ConversionWarning,
    check_target,
    read_dwg_version,
    run_engine,
)


class Job(NamedTuple):
    """One drawing, its output path, and what is already known to be wrong."""

    src: Path
    dst: Path
    error: str | None = None


class Outcome(NamedTuple):
    """What happened to one drawing."""

    status: str
    path: Path
    message: str


def convert(
    src: str | Path,
    dst: str | Path | None = None,
    *,
    version: str | None = None,
    force: bool = False,
    verbose: bool = False,
    timeout: float | None = None,
) -> Path:
    """Convert a single DWG file to DXF.

    Args:
        src: Path to the input .dwg file.
        dst: Output file or existing directory. Defaults to ``src`` with a
            .dxf extension.
        version: DXF version to write, one of ``DXF_VERSIONS``. Defaults to the
            drawing's own version.
        force: Overwrite an existing output file.
        verbose: Print a progress line.
        timeout: Seconds to wait for the engine before giving up.

    Returns:
        Path to the DXF file. An existing file is returned untouched unless
        ``force`` is set.

    Raises:
        ConversionError: On any failure.
    """
    outcome = _convert(Path(src), dst, version, force, timeout)
    if verbose:
        print(outcome.message)
    return outcome.path


def _convert(
    src: Path,
    dst: str | Path | None,
    version: str | None,
    force: bool,
    timeout: float | None,
) -> Outcome:
    if not src.exists():
        raise ConversionError(f"Input file not found: {src}")
    if not src.is_file():
        raise ConversionError(f"Input is not a file: {src}")

    if dst is None:
        dst = src.with_suffix(".dxf")
    else:
        dst = Path(dst)
        if dst.is_dir():
            dst = dst / f"{src.stem}.dxf"
    if _same_file(src, dst):
        raise ConversionError(f"Output would overwrite the input: {src}")

    if dst.exists() and not force:
        return Outcome("skipped", dst, f"  skip  {dst} (already exists)")

    try:
        source_version = read_dwg_version(src)
    except OSError as exc:
        raise ConversionError(f"Cannot read {src}: {exc.strerror or exc}") from exc
    if version is not None:
        version = version.upper()
        check_target(source_version, version)
    if source_version not in (*DXF_VERSIONS, "R13", "R14"):
        warnings.warn(
            f"{src.name}: {source_version} drawings can lose blocks and "
            "dimensions; compare the result with the original",
            ConversionWarning,
            stacklevel=3,
        )

    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        run_engine(src, dst, target=version, timeout=timeout)
    except OSError as exc:
        raise ConversionError(f"Cannot write {dst}: {exc.strerror or exc}") from exc

    return Outcome(
        "ok",
        dst,
        f"  ok    {src} ({_size(src)}) -> {dst} ({_size(dst)}) "
        f"in {time.monotonic() - started:.2f}s",
    )


def batch_convert(
    sources: Iterable[str | Path],
    output_dir: str | Path | None = None,
    *,
    base_dir: str | Path | None = None,
    version: str | None = None,
    force: bool = False,
    verbose: bool = True,
    timeout: float | None = None,
    jobs: int = 1,
) -> dict:
    """Convert multiple files.

    With ``output_dir``, files below ``base_dir`` keep their folder structure.
    Other files go directly into ``output_dir``, unless two of them share a
    name: then every file keeps its path below their common folder.

    Returns:
        A dict with the output paths in ``ok`` and ``skipped``, and a
        ``{"src", "error"}`` dict for each entry of ``failed``.
    """
    base = Path(base_dir) if base_dir is not None else None
    return run_jobs(
        plan_outputs([(Path(s), base) for s in sources], output_dir),
        version=version,
        force=force,
        verbose=verbose,
        timeout=timeout,
        jobs=jobs,
    )


def plan_outputs(
    sources: Iterable[tuple[Path, Path | None]], output_dir: str | Path | None
) -> list[Job]:
    """Give every ``(file, base folder)`` pair an output path of its own."""
    items = list(dict.fromkeys(sources))
    if output_dir is None:
        targets = [src.with_suffix(".dxf") for src, _ in items]
    else:
        out = Path(output_dir)
        targets = [out / _relative(src, base) for src, base in items]
        if len({_key(t) for t in targets}) < len(targets):
            common = _common_folder([src for src, _ in items])
            targets = [out / _relative(src, common) for src, _ in items]

    owners: dict[str, Path] = {}
    jobs = []
    for (src, _), dst in zip(items, targets):
        owner = owners.setdefault(_key(dst), src)
        error = None if owner is src else f"{dst} is already the output of {owner}"
        jobs.append(Job(src, dst, error))
    return jobs


def run_jobs(
    plan: list[Job],
    *,
    version: str | None = None,
    force: bool = False,
    verbose: bool = True,
    timeout: float | None = None,
    jobs: int = 1,
) -> dict:
    """Convert every planned job and return the summary of ``batch_convert``."""

    def work(job: Job) -> tuple[str, object, str]:
        try:
            if job.error:
                raise ConversionError(job.error)
            done = _convert(job.src, job.dst, version, force, timeout)
            return done.status, str(done.path), done.message
        except ConversionError as exc:
            entry = {"src": str(job.src), "error": str(exc)}
            return "failed", entry, f"  FAIL  {job.src}: {exc}"

    results: dict = {"ok": [], "failed": [], "skipped": []}
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for status, entry, message in pool.map(work, plan):
            results[status].append(entry)
            if verbose:
                print(message, flush=True)

    if verbose:
        print(
            f"\n{len(results['ok'])} converted, "
            f"{len(results['skipped'])} skipped, "
            f"{len(results['failed'])} failed"
        )
    return results


def verify_dxf(path: str | Path) -> dict:
    """Read a DXF back with ezdxf and report what it holds."""
    try:
        import ezdxf
    except ImportError:
        return {"verified": False, "error": "ezdxf not installed"}
    try:
        doc = ezdxf.readfile(str(path))
        problems = [entry.message for entry in doc.audit().errors]
    except Exception as exc:
        return {"verified": False, "error": str(exc) or type(exc).__name__}
    entities = Counter(e.dxftype() for layout in doc.layouts for e in layout)
    layers = [layer.dxf.name for layer in doc.layers]
    return {
        "verified": True,
        "version": doc.dxfversion,
        "entity_count": sum(entities.values()),
        "entities": dict(entities.most_common()),
        "layer_count": len(layers),
        "sample_layers": layers[:10],
        "audit_errors": problems,
    }


def _relative(src: Path, base: Path | None) -> Path:
    if base is not None:
        try:
            return _absolute(src).relative_to(_absolute(base)).with_suffix(".dxf")
        except ValueError:
            pass
    return Path(f"{src.stem}.dxf")


def _common_folder(files: list[Path]) -> Path | None:
    try:
        return Path(os.path.commonpath([_absolute(f).parent for f in files]))
    except ValueError:  # files on different Windows drives
        return None


def _absolute(path: Path) -> Path:
    return Path(os.path.abspath(path))


def _key(path: Path) -> str:
    key = os.path.normcase(_absolute(path))
    return key.lower() if sys.platform == "darwin" else key


def _same_file(a: Path, b: Path) -> bool:
    return b.exists() and os.path.samefile(a, b)


def _size(path: Path) -> str:
    size = path.stat().st_size
    return f"{size / 1024 / 1024:.1f} MB" if size >= 1024 * 1024 else f"{size / 1024:.0f} KB"
