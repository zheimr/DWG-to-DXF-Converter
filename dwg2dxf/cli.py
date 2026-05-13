"""dwg2dxf CLI."""
from __future__ import annotations

import argparse
import glob
import sys
from pathlib import Path

from .converter import batch_convert, convert, verify_dxf


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="dwg2dxf",
        description="Convert AutoCAD DWG files to DXF.",
    )
    p.add_argument(
        "input",
        nargs="+",
        help="Input .dwg file(s), directory, or glob pattern",
    )
    p.add_argument("-o", "--out", help="Output file (single) or directory (batch)")
    p.add_argument(
        "-r", "--recursive",
        action="store_true",
        help="Recurse into subdirectories when input is a directory",
    )
    p.add_argument(
        "-f", "--force", action="store_true", help="Overwrite existing DXF files"
    )
    p.add_argument(
        "-q", "--quiet", action="store_true", help="Suppress per-file progress lines"
    )
    p.add_argument(
        "--verify",
        action="store_true",
        help="After conversion, verify each DXF with ezdxf",
    )
    args = p.parse_args(argv)

    # Expand inputs
    sources: list[Path] = []
    for pat in args.input:
        path = Path(pat)
        if path.is_dir():
            pattern = "**/*.dwg" if args.recursive else "*.dwg"
            sources.extend(path.glob(pattern))
            sources.extend(path.glob(pattern.replace(".dwg", ".DWG")))
        elif "*" in pat or "?" in pat:
            sources.extend(Path(p) for p in glob.glob(pat, recursive=args.recursive))
        elif path.is_file():
            sources.append(path)
        else:
            print(f"warning: '{pat}' is not a file, directory, or pattern", file=sys.stderr)

    sources = sorted({s for s in sources if s.suffix.lower() == ".dwg"})
    if not sources:
        print("no .dwg files found", file=sys.stderr)
        return 1

    verbose = not args.quiet
    if verbose:
        print(f"Found {len(sources)} DWG file(s)")

    # Single vs batch
    if len(sources) == 1 and args.out and not Path(args.out).is_dir():
        try:
            out = convert(sources[0], args.out, force=args.force, verbose=verbose)
            if args.verify:
                report = verify_dxf(out)
                print(f"  verify: {report}")
            return 0
        except Exception as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    else:
        results = batch_convert(
            sources, output_dir=args.out, force=args.force, verbose=verbose
        )
        if args.verify:
            for out in results["ok"]:
                report = verify_dxf(out)
                print(f"  verify {Path(out).name}: {report}")
        return 0 if not results["failed"] else 2


if __name__ == "__main__":
    sys.exit(main())
