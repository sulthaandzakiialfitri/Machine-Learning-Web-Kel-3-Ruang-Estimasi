"""Bangun GeoJSON lokal dari batas kecamatan Sumatera Barat yang dipatok."""

import ast
import json
from pathlib import Path
import sys
from urllib.request import urlopen

SOURCE_COMMIT = "2c0d8c791af7ca55ee06d17b8f34813e8e6bf1b1"
SOURCE_URL = (
    "https://raw.githubusercontent.com/cahyadsn/wilayah_boundaries/"
    f"{SOURCE_COMMIT}/db/kec/wilayah_boundaries_kec_13.sql"
)
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from predictor import PricePredictor


OUTPUT = ROOT / "static" / "data" / "padang_kecamatan.geojson"
MODEL = ROOT / "models" / "model_prediksi_harga_rumah_padang.pkl"


def _ring_area(ring):
    return sum(
        ring[index - 1][0] * point[1] - point[0] * ring[index - 1][1]
        for index, point in enumerate(ring)
    ) / 2


def _ring_centroid(ring):
    twice_area = 0.0
    x_total = 0.0
    y_total = 0.0
    for index, point in enumerate(ring):
        previous = ring[index - 1]
        cross = previous[0] * point[1] - point[0] * previous[1]
        twice_area += cross
        x_total += (previous[0] + point[0]) * cross
        y_total += (previous[1] + point[1]) * cross
    if abs(twice_area) < 1e-15:
        return [sum(point[0] for point in ring[:-1]) / (len(ring) - 1),
                sum(point[1] for point in ring[:-1]) / (len(ring) - 1)]
    return [x_total / (3 * twice_area), y_total / (3 * twice_area)]


def _inside_ring(point, ring):
    x, y = point
    inside = False
    for index, current in enumerate(ring):
        previous = ring[index - 1]
        x1, y1 = previous
        x2, y2 = current
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _inside_polygon(point, polygon):
    return _inside_ring(point, polygon[0]) and not any(
        _inside_ring(point, hole) for hole in polygon[1:]
    )


def _polygon_area(polygon):
    return max(0.0, abs(_ring_area(polygon[0])) - sum(abs(_ring_area(ring)) for ring in polygon[1:]))


def _polygon_representative_point(polygon):
    """Return an interior point from the outer ring, falling back to scan lines."""
    centroid = _ring_centroid(polygon[0])
    if _inside_polygon(centroid, polygon):
        return centroid

    ring = polygon[0]
    min_y = min(point[1] for point in ring)
    max_y = max(point[1] for point in ring)
    best = None
    for sample in range(1, 129):
        y = min_y + (max_y - min_y) * sample / 129
        crossings = []
        for index, point in enumerate(ring):
            previous = ring[index - 1]
            x1, y1 = previous
            x2, y2 = point
            if (y1 <= y < y2) or (y2 <= y < y1):
                crossings.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        crossings.sort()
        for left, right in zip(crossings[::2], crossings[1::2]):
            candidate = [(left + right) / 2, y]
            width = right - left
            if width > 0 and _inside_polygon(candidate, polygon) and (best is None or width > best[0]):
                best = (width, candidate)
    if best is None:
        raise ValueError("Tidak dapat menentukan titik representatif di dalam batas kecamatan")
    return best[1]


def representative_point(geometry):
    """Return one point inside the largest land polygon for a district."""
    coordinates = geometry["coordinates"]
    polygons = coordinates if geometry["type"] == "MultiPolygon" else [coordinates]
    polygon = max(polygons, key=_polygon_area)
    return _polygon_representative_point(polygon)


def _swap_coordinates(value):
    if len(value) == 2 and all(isinstance(item, (int, float)) for item in value):
        latitude, longitude = value
        if not (-2 < latitude < 0 and 99 < longitude < 102):
            raise ValueError("Koordinat batas kecamatan berada di luar Kota Padang")
        return [longitude, latitude]
    return [_swap_coordinates(item) for item in value]


def convert_sql(sql: str) -> dict:
    features = []
    for line in sql.splitlines():
        line = line.strip().rstrip(",;")
        if not line.startswith("('13.71."):
            continue
        code, name, _, _, geometry_text = ast.literal_eval(line)
        coordinates = json.loads(geometry_text)
        geometry_type = "MultiPolygon" if isinstance(coordinates[0][0][0], list) else "Polygon"
        geometry = {"type": geometry_type, "coordinates": _swap_coordinates(coordinates)}
        features.append({
            "type": "Feature",
            "properties": {"code": code, "name": name, "marker": representative_point(geometry)},
            "geometry": geometry,
        })
    return {"type": "FeatureCollection", "features": features}


def main():
    with urlopen(SOURCE_URL, timeout=30) as response:
        sql = response.read().decode("utf-8")
    data = convert_sql(sql)
    names = {feature["properties"]["name"] for feature in data["features"]}
    known = set(PricePredictor.from_file(MODEL).districts)
    if len(data["features"]) != 11 or names != known:
        raise ValueError("Batas kecamatan tidak cocok dengan daftar kecamatan model")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"GeoJSON disimpan: {OUTPUT} ({len(names)} kecamatan)")


if __name__ == "__main__":
    main()
