import hashlib
from io import BytesIO
import pickle
from pathlib import Path
import shutil

import pytest
from openpyxl import Workbook

from app import create_app


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "model_prediksi_harga_rumah_padang.pkl"
VALID_INPUT = {
    "luas_bangunan": 100,
    "luas_tanah": 120,
    "kamar_tidur": 3,
    "kamar_mandi": 2,
    "kecamatan": "Kuranji",
}
HEADERS = ["LB (m²)", "LT (m²)", "KT", "KM", "Kecamatan", "Harga Jual (Rp)"]


@pytest.fixture
def client():
    app = create_app(model_path=MODEL)
    app.config["TESTING"] = True
    return app.test_client()


def workbook(rows, sheet="Data", headers=HEADERS):
    book = Workbook()
    page = book.active
    page.title = sheet
    page.append(headers)
    for row in rows:
        page.append(row)
    stream = BytesIO()
    book.save(stream)
    stream.seek(0)
    return stream


def training_rows(row_count=48):
    districts = ["Kuranji", "Pauh", "Nanggalo"]
    rows = []
    for index in range(row_count):
        building = 45 + index
        land = 60 + index * 2
        bedrooms = index % 5 + 1
        bathrooms = index % 3 + 1
        district = districts[index % len(districts)]
        price = 10_000_000 * building + 2_000_000 * land + 15_000_000 * bedrooms + index * 1_000_000
        rows.append([building, land, bedrooms, bathrooms, district, price])
    return rows


def test_four_pages_and_dashboard_metadata(client):
    for route in ("/", "/dataset", "/prediksi", "/tentang-kami"):
        response = client.get(route)
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        for link in ('href="/"', 'href="/dataset"', 'href="/prediksi"', 'href="/tentang-kami"'):
            assert link in html
    dashboard = client.get("/").get_data(as_text=True)
    assert "239" in dashboard and "191" in dashboard and "48" in dashboard
    assert "502.616.753" in dashboard and "609.890.441" in dashboard
    assert "7,723 × 10¹⁷ Rp²" in dashboard and "7,549 × 10¹⁷ Rp²" in dashboard
    assert "Distribusi harga penawaran" in dashboard


def test_dashboard_rechecks_source_when_file_changes(client, monkeypatch):
    import app as website_app

    # Exercise the source-dataset fallback explicitly; current model artifacts
    # may also carry a valid distribution from their own training workbook.
    client.application.extensions["active_distribution"] = None
    checks = []
    def distribution(path, checksum):
        checks.append((path, checksum))
        return [{"label": "Uji", "count": 1, "width": 100}] if len(checks) == 1 else None

    monkeypatch.setattr(website_app, "training_distribution", distribution)
    assert "Uji" in client.get("/").get_data(as_text=True)
    assert "Grafik belum tersedia" in client.get("/").get_data(as_text=True)
    assert len(checks) == 2


def test_prediction_page_keeps_five_fields_and_map(client):
    html = client.get("/prediksi").get_data(as_text=True)
    for field in VALID_INPUT:
        assert f'name="{field}"' in html
    assert 'id="district-map"' in html
    assert "padang_kecamatan.geojson" in html
    assert "tile.openstreetmap.org" in html


def test_prediction_map_card_precedes_specifications_on_every_viewport(client):
    html = client.get("/prediksi").get_data(as_text=True)

    assert html.index('id="map-title"') < html.index('id="form-title"')


def test_dataset_page_exposes_inspection_and_retraining_actions(client):
    html = client.get("/dataset").get_data(as_text=True)

    assert 'id="upload-button"' in html
    assert 'id="retrain-button"' in html
    assert 'formaction="/dataset/retrain"' in html
    assert "Latih ulang model" in html
    assert "akan langsung menggantikan model aktif" in html


def test_dataset_filename_label_wraps_long_names(client):
    html = client.get("/dataset").get_data(as_text=True)

    assert 'id="file-name" class="mt-2 text-xs text-muted break-words"' in html


def test_about_page_has_exact_team(client):
    html = client.get("/tentang-kami").get_data(as_text=True)
    for text in (
        "Nabila Mudika Putri", "2411081036", "Project Manager",
        "Muhammad Gibran Pangestu", "2411083021", "Data Analyst",
        "Sulthaan Dzakii Alfitri", "2411082032", "Programmer",
    ):
        assert text in html


def test_upload_reports_cleaning_without_changing_model(client):
    before_hash = hashlib.sha256(MODEL.read_bytes()).hexdigest()
    before_prediction = client.post("/api/predict", json=VALID_INPUT).get_json()
    rows = [
        [100, 120, 3, 2, "Kuranji", 500_000_000],
        [100, 120, 3, 2, "Kuranji", 500_000_000],
        [0, 120, 3, 2, "Kuranji", 500_000_000],
        [100, None, 3, 2, "Kuranji", 500_000_000],
    ]
    response = client.post("/dataset/upload", data={"dataset": (workbook(rows), "uji.xlsx")})
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    for text in ("4 baris awal", "1 baris tidak lengkap", "1 baris tidak valid", "1 duplikat", "1 baris bersih"):
        assert text in html
    assert "Periksa dataset saja tidak mengubah model aktif" in html
    assert hashlib.sha256(MODEL.read_bytes()).hexdigest() == before_hash
    assert client.post("/api/predict", json=VALID_INPUT).get_json() == before_prediction
    assert "239" in client.get("/").get_data(as_text=True)


def test_retraining_persists_model_and_updates_predictions_and_dashboard(tmp_path):
    import app as website_app

    model_path = tmp_path / "active.pkl"
    shutil.copyfile(MODEL, model_path)
    app = website_app.create_app(model_path=model_path)
    app.config["TESTING"] = True
    client = app.test_client()
    before_hash = hashlib.sha256(model_path.read_bytes()).hexdigest()
    before_prediction = client.post("/api/predict", json=VALID_INPUT).get_json()

    response = client.post(
        "/dataset/retrain",
        data={"dataset": (workbook(training_rows()), "latih.xlsx")},
        content_type="multipart/form-data",
    )

    html = response.get_data(as_text=True)
    after_prediction = client.post("/api/predict", json=VALID_INPUT).get_json()
    assert response.status_code == 200
    assert "Model berhasil dilatih dan diaktifkan" in html
    assert "Regresi Linier Sederhana" in html and "Regresi Linier Berganda" in html
    assert before_prediction["prediksi_rupiah"] != after_prediction["prediksi_rupiah"]
    assert hashlib.sha256(model_path.read_bytes()).hexdigest() != before_hash

    dashboard = client.get("/").get_data(as_text=True)
    assert "48 baris bersih" in dashboard
    with model_path.open("rb") as handle:
        saved_artifact = pickle.load(handle)
    assert saved_artifact["ringkasan_pelatihan"]["clean"] == 48
    assert saved_artifact["distribusi_harga"]

    restarted = website_app.create_app(model_path=model_path).test_client()
    restarted_prediction = restarted.post("/api/predict", json=VALID_INPUT).get_json()
    assert restarted_prediction["prediksi_rupiah"] == pytest.approx(after_prediction["prediksi_rupiah"])
    assert "48 baris bersih" in restarted.get("/").get_data(as_text=True)


def test_retraining_with_too_few_rows_preserves_active_model(tmp_path):
    model_path = tmp_path / "active.pkl"
    shutil.copyfile(MODEL, model_path)
    app = create_app(model_path=model_path)
    app.config["TESTING"] = True
    client = app.test_client()
    old_predictor = app.extensions["price_predictor"]
    before_hash = hashlib.sha256(model_path.read_bytes()).hexdigest()
    before_prediction = client.post("/api/predict", json=VALID_INPUT).get_json()

    response = client.post(
        "/dataset/retrain",
        data={"dataset": (workbook(training_rows(12)), "kecil.xlsx")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 422
    assert "minimal 30 baris bersih" in response.get_data(as_text=True)
    assert "Model aktif tetap tidak berubah" in response.get_data(as_text=True)
    assert app.extensions["price_predictor"] is old_predictor
    assert hashlib.sha256(model_path.read_bytes()).hexdigest() == before_hash
    assert client.post("/api/predict", json=VALID_INPUT).get_json() == before_prediction


def test_retraining_save_failure_keeps_previous_model(tmp_path, monkeypatch):
    import app as website_app

    model_path = tmp_path / "active.pkl"
    shutil.copyfile(MODEL, model_path)
    app = website_app.create_app(model_path=model_path)
    app.config["TESTING"] = True
    client = app.test_client()
    old_predictor = app.extensions["price_predictor"]
    before_hash = hashlib.sha256(model_path.read_bytes()).hexdigest()
    before_prediction = client.post("/api/predict", json=VALID_INPUT).get_json()

    def fail_save(*args, **kwargs):
        raise OSError("disk unavailable")

    monkeypatch.setattr(website_app.os, "replace", fail_save)
    response = client.post(
        "/dataset/retrain",
        data={"dataset": (workbook(training_rows()), "latih.xlsx")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 500
    assert "Model baru tidak dapat disimpan" in response.get_data(as_text=True)
    assert "Periksa izin tulis folder model dan ruang penyimpanan" in response.get_data(as_text=True)
    assert "Model aktif tetap tidak berubah" in response.get_data(as_text=True)
    assert app.extensions["price_predictor"] is old_predictor
    assert hashlib.sha256(model_path.read_bytes()).hexdigest() == before_hash
    assert not list(tmp_path.glob(".active.pkl.*.tmp"))
    assert client.post("/api/predict", json=VALID_INPUT).get_json() == before_prediction


@pytest.mark.parametrize("name,stream,status", [
    ("data.csv", BytesIO(b"not xlsx"), 400),
    ("data.xlsx", BytesIO(b"not xlsx"), 400),
    ("data.xlsx", workbook([[100, 120, 3, 2, "Kuranji", 500_000_000]], sheet="Lain"), 400),
    ("data.xlsx", workbook([[100, 120]], headers=["LB (m²)", "LT (m²)"]), 400),
    ("data.xlsx", workbook([]), 400),
])
def test_upload_rejects_invalid_workbooks(client, name, stream, status):
    response = client.post("/dataset/upload", data={"dataset": (stream, name)})
    assert response.status_code == status
    assert "Dataset" in response.get_data(as_text=True)


def test_upload_rejects_file_over_10_mb(client):
    response = client.post("/dataset/upload", data={"dataset": (BytesIO(b"x" * (10 * 1024 * 1024 + 1)), "besar.xlsx")})
    assert response.status_code == 413
    assert "10 MB" in response.get_data(as_text=True)


def test_upload_rejects_multiple_files(client):
    response = client.post("/dataset/upload", data={"dataset": [
        (workbook([[100, 120, 3, 2, "Kuranji", 500_000_000]]), "satu.xlsx"),
        (workbook([[100, 120, 3, 2, "Kuranji", 500_000_000]]), "dua.xlsx"),
    ]})
    assert response.status_code == 400
    assert "tepat satu file" in response.get_data(as_text=True)


def test_missing_model_does_not_block_other_pages(tmp_path):
    client = create_app(model_path=tmp_path / "missing.pkl").test_client()
    for route in ("/", "/dataset", "/prediksi", "/tentang-kami"):
        assert client.get(route).status_code == 200
    assert "Model belum tersedia" in client.get("/prediksi").get_data(as_text=True)
    assert client.post("/api/predict", json=VALID_INPUT).status_code == 503
