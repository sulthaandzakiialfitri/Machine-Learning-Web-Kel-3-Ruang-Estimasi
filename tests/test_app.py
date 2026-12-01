import pickle
from pathlib import Path

import pandas as pd
import pytest

from app import create_app


ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "models" / "model_prediksi_harga_rumah_padang.pkl"
VALID_INPUT = {
    "luas_bangunan": 100,
    "luas_tanah": 120,
    "kamar_tidur": 3,
    "kamar_mandi": 2,
    "kecamatan": "Kuranji",
}


@pytest.fixture
def client():
    app = create_app(model_path=MODEL_PATH)
    app.config["TESTING"] = True
    return app.test_client()


def test_prediction_page_shows_five_inputs_and_known_districts(client):
    response = client.get("/prediksi")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Prediksi Harga Rumah" in html
    for field in VALID_INPUT:
        assert f'name="{field}"' in html
    assert '<option value="Kuranji">Kuranji</option>' in html
    assert "harga penawaran" in html.lower()


def test_prediction_matches_saved_pipeline(client):
    with MODEL_PATH.open("rb") as handle:
        artifact = pickle.load(handle)
    row = pd.DataFrame([{
        "LB (m²)": 100.0,
        "LT (m²)": 120.0,
        "KT": 3,
        "KM": 2,
        "Kecamatan": "Kuranji",
    }], columns=artifact["fitur_berganda"])
    expected = float(artifact["model_berganda"].predict(row)[0])

    response = client.post("/api/predict", json=VALID_INPUT)
    data = response.get_json()
    assert response.status_code == 200
    assert data["prediksi_rupiah"] == pytest.approx(expected)
    assert data["keterangan"] == "Estimasi harga penawaran"
    assert data["peringatan"] == []


def test_reloading_saved_model_preserves_prediction():
    first = create_app(model_path=MODEL_PATH).test_client()
    second = create_app(model_path=MODEL_PATH).test_client()
    first_result = first.post("/api/predict", json=VALID_INPUT).get_json()
    second_result = second.post("/api/predict", json=VALID_INPUT).get_json()
    assert first_result["prediksi_rupiah"] == pytest.approx(second_result["prediksi_rupiah"])


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"luas_bangunan": 0}, "luas_bangunan"),
        ({"luas_tanah": -1}, "luas_tanah"),
        ({"kamar_tidur": 2.5}, "kamar_tidur"),
        ({"kamar_mandi": -1}, "kamar_mandi"),
        ({"kecamatan": "Tidak dikenal"}, "kecamatan"),
        ({"kecamatan": ""}, "kecamatan"),
        ({"luas_tanah": None}, "luas_tanah"),
        ({"luas_tanah": float("nan")}, "luas_tanah"),
        ({"luas_bangunan": float("inf")}, "luas_bangunan"),
        ({"kamar_tidur": True}, "kamar_tidur"),
        ({"kamar_mandi": "3"}, "kamar_mandi"),
        ({"luas_bangunan": "100"}, "luas_bangunan"),
    ],
)
def test_invalid_inputs_return_field_error(client, changes, field):
    response = client.post("/api/predict", json={**VALID_INPUT, **changes})
    assert response.status_code == 422
    assert response.get_json()["kesalahan"][field]


def test_missing_input_returns_field_error(client):
    payload = {key: value for key, value in VALID_INPUT.items() if key != "kamar_mandi"}
    response = client.post("/api/predict", json=payload)
    assert response.status_code == 422
    assert response.get_json()["kesalahan"]["kamar_mandi"]


def test_non_object_json_returns_422(client):
    response = client.post("/api/predict", json=[1, 2, 3])
    assert response.status_code == 422


def test_outside_training_range_keeps_raw_prediction(client):
    payload = {**VALID_INPUT, "luas_bangunan": 2000}
    response = client.post("/api/predict", json=payload)
    assert response.status_code == 200
    data = response.get_json()
    assert isinstance(data["prediksi_rupiah"], (int, float))
    assert any("Luas bangunan" in warning for warning in data["peringatan"])


def test_missing_model_shows_status_and_returns_503(tmp_path):
    client = create_app(model_path=tmp_path / "missing.pkl").test_client()
    html = client.get("/prediksi").get_data(as_text=True)
    assert "Model belum tersedia" in html
    assert "File model tidak ditemukan" in html
    response = client.post("/api/predict", json=VALID_INPUT)
    assert response.status_code == 503
    assert "Model belum tersedia" in response.get_json()["pesan"]


def test_corrupt_model_shows_status_and_returns_503(tmp_path):
    model_path = tmp_path / "corrupt.pkl"
    model_path.write_bytes(b"not a pickle")
    client = create_app(model_path=model_path).test_client()
    html = client.get("/prediksi").get_data(as_text=True)
    assert "Model belum tersedia" in html
    assert "File model tidak dapat dimuat" in html
    assert client.post("/api/predict", json=VALID_INPUT).status_code == 503


def test_incompatible_sklearn_version_returns_503(tmp_path):
    with MODEL_PATH.open("rb") as handle:
        artifact = pickle.load(handle)
    artifact["versi_sklearn"] = "0.0"
    model_path = tmp_path / "incompatible.pkl"
    with model_path.open("wb") as handle:
        pickle.dump(artifact, handle)
    client = create_app(model_path=model_path).test_client()
    html = client.get("/prediksi").get_data(as_text=True)
    assert "Model belum tersedia" in html
    assert "Versi scikit-learn tidak cocok" in html
    assert client.post("/api/predict", json=VALID_INPUT).status_code == 503


@pytest.mark.parametrize("raw_value", [-1.0, float("nan"), float("inf")])
def test_unusable_model_output_is_not_shown_as_estimate(raw_value, monkeypatch):
    app = create_app(model_path=MODEL_PATH)
    monkeypatch.setattr(
        app.extensions["price_predictor"].model,
        "predict",
        lambda row: [raw_value],
    )
    response = app.test_client().post("/api/predict", json=VALID_INPUT)
    assert response.status_code == 500
    assert "prediksi_rupiah" not in response.get_json()
    assert "tidak layak" in response.get_json()["pesan"]


def test_non_json_body_is_rejected(client):
    response = client.post("/api/predict", data="not json", content_type="text/plain")
    assert response.status_code == 422
    assert response.get_json()["kesalahan"]["form"]
