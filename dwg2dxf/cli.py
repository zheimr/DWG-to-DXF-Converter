"""dwg2dxf command line."""
from __future__ import annotations

import argparse
import glob
import importlib.util
import math
import sys
import warnings
from pathlib import Path

from . import __version__
from .converter import Job, plan_outputs, run_jobs, verify_dxf
from .engine import DXF_VERSIONS, ConversionError, ConversionWarning, engine_version

EXIT_OK = 0
EXIT_NO_INPUT = 1
EXIT_FAILED = 2


class _VersionAction(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        try:
            engine = engine_version()
        except ConversionError as exc:
            engine = f"no engine: {exc}"
        print(f"dwg2dxf {__version__} ({engine})")
        parser.exit()


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dwg2dxf",
        description="Convert AutoCAD DWG drawings to DXF.",
        epilog="Exit codes: 0 all converted, 1 no DWG found, 2 something failed.",
    )
    p.add_argument("input", nargs="+", help="DWG file, folder, or glob pattern")
    p.add_argument("-o", "--out", help="output file (one input file) or folder")
    p.add_argument(
        "-r", "--recursive", action="store_true", help="look into subfolders"
    )
    p.add_argument(
        "-f", "--force", action="store_true", help="overwrite existing DXF files"
    )
    p.add_argument(
        "-j", "--jobs", type=_positive_int, default=1, metavar="N",
        help="convert N drawings at the same time (default: 1)",
    )
    p.add_argument(
        "--dxf-version", type=str.upper, choices=DXF_VERSIONS, metavar="VERSION",
        help=f"write an older DXF version: {', '.join(DXF_VERSIONS)} "
             "(default: the drawing's own)",
    )
    p.add_argument(
        "--timeout", type=_positive_timeout, metavar="SECONDS",
        help="give up on a drawing after this long",
    )
    p.add_argument(
        "--verify", action="store_true",
        help="read each new DXF back with ezdxf and fail if that is impossible",
    )
    p.add_argument("-q", "--quiet", action="store_true", help="only print problems")
    p.add_argument(
        "--version", action=_VersionAction, nargs=0, help="print versions and exit"
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    if args.verify and importlib.util.find_spec("ezdxf") is None:
        parser.error("--verify needs ezdxf: pip install ezdxf")

    sources, missing = _collect(args.input, args.recursive)
    for name in missing:
        print(f"error: no such file, folder, or match: {name}", file=sys.stderr)
    if not sources:
        print("no .dwg files found", file=sys.stderr)
        return EXIT_NO_INPUT

    with warnings.catch_warnings():
        warnings.simplefilter("always", ConversionWarning)
        warnings.showwarning = _print_warning
        results = _convert_all(sources, args)

    failed = bool(missing or results["failed"])
    if args.verify:
        for out in results["ok"]:
            failed |= not _verify(out, quiet=args.quiet)
    return EXIT_FAILED if failed else EXIT_OK


def _convert_all(sources: list[tuple[Path, Path | None]], args) -> dict:
    if args.out and _is_output_file(args.out, sources):
        plan = [Job(sources[0][0], Path(args.out))]
    else:
        plan = plan_outputs(sources, args.out)
    if not args.quiet:
        print(f"Found {len(plan)} DWG file(s)")
    results = run_jobs(
        plan,
        version=args.dxf_version,
        force=args.force,
        verbose=not args.quiet,
        timeout=args.timeout,
        jobs=args.jobs,
    )
    if args.quiet:
        for entry in results["failed"]:
            print(f"error: {entry['src']}: {entry['error']}", file=sys.stderr)
    return results


def _collect(
    inputs: list[str], recursive: bool
) -> tuple[list[tuple[Path, Path | None]], list[str]]:
    """Expand the inputs to ``(file, folder it was found in)`` pairs."""
    found: dict[Path, Path | None] = {}
    missing = []
    for item in inputs:
        path = Path(item)
        if path.is_dir():
            found.update((f, path) for f in _drawings_in(path, recursive))
        elif path.is_file():
            found.setdefault(path, None)
        else:
            matches = [Path(m) for m in sorted(glob.glob(item, recursive=recursive))]
            base = _glob_base(item)
            files = [m for m in matches if m.is_file() and _is_dwg(m)]
            if not files:
                missing.append(item)
            for match in files:
                found.setdefault(match, base)
    return list(found.items()), missing


def _drawings_in(folder: Path, recursive: bool) -> list[Path]:
    entries = folder.rglob("*") if recursive else folder.iterdir()
    return sorted(e for e in entries if _is_dwg(e) and e.is_file())


def _is_dwg(path: Path) -> bool:
    return path.suffix.lower() == ".dwg"


def _glob_base(pattern: str) -> Path:
    """Return the folder in front of the first wildcard."""
    parts = Path(pattern).parts
    first = next((i for i, part in enumerate(parts) if glob.has_magic(part)), 0)
    return Path(*parts[:first])


def _is_output_file(out: str, sources: list) -> bool:
    path = Path(out)
    return len(sources) == 1 and path.suffix.lower() == ".dxf" and not path.is_dir()


def _verify(path: str, *, quiet: bool) -> bool:
    report = verify_dxf(path)
    if not report["verified"]:
        print(f"  FAIL  {path}: cannot be read back: {report['error']}", file=sys.stderr)
        return False
    if not quiet:
        kinds = ", ".join(f"{n} {kind}" for kind, n in list(report["entities"].items())[:6])
        print(
            f"  read  {path}: {report['version']}, "
            f"{report['entity_count']} entities ({kinds or 'empty drawing'}), "
            f"{report['layer_count']} layers"
        )
        for problem in report["audit_errors"]:
            print(f"        note: {problem}")
    return True


def _print_warning(message, category, filename, lineno, file=None, line=None):
    print(f"  WARN  {message}", file=sys.stderr)


def _positive_timeout(text: str) -> float:
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return value


def _positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


if __name__ == "__main__":
    sys.exit(main())
