"""DWG → DXF conversion logic."""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Iterable

# .NET globalization workaround for aspose-cad on Linux containers without ICU
os.environ.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")


class ConversionError(RuntimeError):
    """Raised when conversion fails."""


def _import_aspose():
    """Lazy import so that `dwg2dxf --help` doesn't trigger the 228MB load."""
    try:
        import aspose.cad as cad
    except ImportError as exc:
        raise ConversionError(
            "aspose-cad is not installed. Run: pip install aspose-cad"
        ) from exc
    return cad


def convert(
    src: str | Path,
    dst: str | Path | None = None,
    *,
    force: bool = False,
    verbose: bool = False,
) -> Path:
    """Convert a single DWG file to DXF.

    Args:
        src: Path to input .dwg file.
        dst: Output path. If None, uses src with .dxf extension.
        force: Overwrite existing output file.
        verbose: Print timing info.

    Returns:
        Path to the created DXF file.

    Raises:
        ConversionError: On any failure.
    """
    src = Path(src)
    if not src.exists():
        raise ConversionError(f"Input file not found: {src}")
    if not src.is_file():
        raise ConversionError(f"Input is not a file: {src}")

    if dst is None:
        dst = src.with_suffix(".dxf")
    else:
        dst = Path(dst)
        if dst.is_dir():
            dst = dst / (src.stem + ".dxf")

    if dst.exists() and not force:
        if verbose:
            print(f"  skip (already exists): {dst.name}")
        return dst

    dst.parent.mkdir(parents=True, exist_ok=True)

    cad = _import_aspose()
    t0 = time.time()
    try:
        image = cad.Image.load(str(src))
        image.save(str(dst), cad.imageoptions.DxfOptions())
    except Exception as exc:
        raise ConversionError(f"Conversion failed for {src.name}: {exc}") from exc

    if verbose:
        size_in_mb = src.stat().st_size / 1024 / 1024
        size_out_mb = dst.stat().st_size / 1024 / 1024
        print(
            f"  ✓ {src.name} ({size_in_mb:.1f}MB) → "
            f"{dst.name} ({size_out_mb:.1f}MB) in {time.time()-t0:.0f}s"
        )
    return dst


def batch_convert(
    sources: Iterable[str | Path],
    output_dir: str | Path | None = None,
    *,
    force: bool = False,
    verbose: bool = True,
) -> dict:
    """Convert multiple files. Returns summary dict."""
    sources = [Path(s) for s in sources]
    if output_dir is not None:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

    results = {"ok": [], "failed": [], "skipped": []}
    for src in sources:
        out = (
            output_dir / (src.stem + ".dxf") if output_dir else src.with_suffix(".dxf")
        )
        try:
            existed = out.exists()
            convert(src, out, force=force, verbose=verbose)
            (results["skipped"] if existed and not force else results["ok"]).append(
                str(out)
            )
        except ConversionError as exc:
            if verbose:
                print(f"  ✗ {src.name}: {exc}")
            results["failed"].append({"src": str(src), "error": str(exc)})

    if verbose:
        print(
            f"\n{len(results['ok'])} converted, "
            f"{len(results['skipped'])} skipped, "
            f"{len(results['failed'])} failed"
        )
    return results


def verify_dxf(path: str | Path) -> dict:
    """Quick sanity check on a DXF using ezdxf (if installed)."""
    try:
        import ezdxf
    except ImportError:
        return {"verified": False, "error": "ezdxf not installed"}
    try:
        doc = ezdxf.readfile(str(path))
        msp = doc.modelspace()
        entity_count = sum(1 for _ in msp)
        layers = [L.dxf.name for L in doc.layers]
        return {
            "verified": True,
            "version": doc.dxfversion,
            "entity_count": entity_count,
            "layer_count": len(layers),
            "sample_layers": layers[:10],
        }
    except Exception as exc:
        return {"verified": False, "error": str(exc)}
