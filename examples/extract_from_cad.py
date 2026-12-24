"""
Example: extract polyline centroids from a CAD layer and convert to WGS84.

Real-world use case: fiber optic GIS — extracting manhole positions from
municipal CAD drawings (Kocaeli Metropolitan Municipality fiber project).
"""
from pathlib import Path

from dwg2dxf import convert
import ezdxf
from pyproj import Transformer


def extract_layer_centroids(
    dwg_path: str,
    layer_keyword: str,
    src_crs: str = "EPSG:5254",
    offset_xy: tuple = (480000, 4361500),
) -> list[dict]:
    """Convert DWG → DXF, extract polylines on matching layers, return WGS84 centroids.

    Args:
        dwg_path: Path to DWG file.
        layer_keyword: Substring to match in layer names (e.g. "EK ODASI").
        src_crs: Source CRS (default: TUREF 3deg zone 30°E, common in Turkey).
        offset_xy: (X, Y) offset to add to CAD coords to get true projected coords.

    Returns:
        List of dicts with {lat, lon, cad_x, cad_y, size_m, layer}.
    """
    dxf_path = convert(dwg_path)
    doc = ezdxf.readfile(str(dxf_path))
    msp = doc.modelspace()

    transformer = Transformer.from_crs(src_crs, "EPSG:4326", always_xy=True)

    items = []
    for entity in msp:
        if entity.dxftype() == "LWPOLYLINE":
            verts = [(v.x, v.y) for v in entity.vertices_in_wcs()]
        elif entity.dxftype() == "POLYLINE":
            verts = [(v.x, v.y) for v in entity.points_in_wcs()]
        else:
            continue
        if layer_keyword.lower() not in entity.dxf.layer.lower():
            continue
        if not verts:
            continue
        cx = sum(v[0] for v in verts) / len(verts)
        cy = sum(v[1] for v in verts) / len(verts)
        xs = [v[0] for v in verts]
        ys = [v[1] for v in verts]
        size_m = max(max(xs) - min(xs), max(ys) - min(ys))

        easting = cx + offset_xy[0]
        northing = cy + offset_xy[1]
        lon, lat = transformer.transform(easting, northing)

        items.append({
            "lat": lat, "lon": lon,
            "cad_x": cx, "cad_y": cy,
            "size_m": size_m, "layer": entity.dxf.layer,
        })
    return items


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("usage: extract_from_cad.py <dwg_file> <layer_keyword>")
        sys.exit(1)
    items = extract_layer_centroids(sys.argv[1], sys.argv[2])
    print(f"Found {len(items)} items on layers matching '{sys.argv[2]}'")
    for item in items[:5]:
        print(f"  lat={item['lat']:.5f}, lon={item['lon']:.5f}  "
              f"size={item['size_m']:.2f}m  layer={item['layer']}")
