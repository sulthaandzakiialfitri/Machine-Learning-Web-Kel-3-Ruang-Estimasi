import json
from math import isfinite
from pathlib import Path
import subprocess
import sys

from scripts.build_map import convert_sql


ROOT = Path(__file__).resolve().parents[1]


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


def _inside_geometry(point, geometry):
    polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    return any(
        _inside_ring(point, polygon[0]) and not any(_inside_ring(point, hole) for hole in polygon[1:])
        for polygon in polygons
    )


def test_sql_conversion_reverses_lat_lon_and_keeps_district_name():
    text = "\t('13.71.09','Kuranji',-0.8,100.4,'[[[-0.8,100.4],[-0.8,100.6],[-1.0,100.6],[-1.0,100.4],[-0.8,100.4]]]');"
    result = convert_sql(text)
    assert result["type"] == "FeatureCollection"
    assert result["features"][0]["properties"]["code"] == "13.71.09"
    assert result["features"][0]["properties"]["name"] == "Kuranji"
    assert result["features"][0]["geometry"]["coordinates"][0][0] == [100.4, -0.8]
    marker = result["features"][0]["properties"]["marker"]
    assert abs(marker[0] - 100.5) < 1e-10
    assert abs(marker[1] + 0.9) < 1e-10
    assert _inside_geometry(marker, result["features"][0]["geometry"])


def test_local_geojson_contains_all_model_districts():
    data = json.loads((ROOT / "static" / "data" / "padang_kecamatan.geojson").read_text(encoding="utf-8"))
    names = {feature["properties"]["name"] for feature in data["features"]}
    expected = {
        "Bungus Teluk Kabung", "Koto Tangah", "Kuranji", "Lubuk Begalung",
        "Lubuk Kilangan", "Nanggalo", "Padang Barat", "Padang Selatan",
        "Padang Timur", "Padang Utara", "Pauh",
    }
    assert names == expected
    assert len(data["features"]) == 11
    for feature in data["features"]:
        marker = feature["properties"]["marker"]
        assert len(marker) == 2
        assert all(isfinite(value) for value in marker)
        assert _inside_geometry(marker, feature["geometry"])


def test_map_builder_imports_project_modules_when_run_from_scripts_directory():
    script = ROOT / "scripts" / "build_map.py"
    code = (
        "import runpy, sys; "
        f"sys.path[0] = {str(script.parent)!r}; "
        f"runpy.run_path({str(script)!r}, run_name='map_import_test')"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
