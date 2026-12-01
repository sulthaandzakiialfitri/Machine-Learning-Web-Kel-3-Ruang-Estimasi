from io import BytesIO

import numpy as np
import pandas as pd
import pytest
from openpyxl import Workbook

from dataset import COLUMNS, parse_workbook
from predictor import PricePredictor
from training import TrainingError, split_by_feature_groups, train_workbook


def make_workbook(row_count=48):
    book = Workbook()
    sheet = book.active
    sheet.title = "Data"
    sheet.append(COLUMNS)
    districts = ["Kuranji", "Pauh", "Nanggalo"]
    for index in range(row_count):
        building = 45 + index
        land = 60 + index * 2
        bedrooms = index % 5 + 1
        bathrooms = index % 3 + 1
        district = districts[index % len(districts)]
        price = 10_000_000 * building + 2_000_000 * land + 15_000_000 * bedrooms + index * 1_000_000
        sheet.append([building, land, bedrooms, bathrooms, district, price])
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def test_parser_returns_report_and_clean_rows():
    report, cleaned = parse_workbook(make_workbook(36))

    assert report.initial == 36
    assert report.clean == 36
    assert len(cleaned) == 36
    assert list(cleaned.columns) == COLUMNS


def test_grouped_split_keeps_identical_features_together():
    frame = pd.DataFrame(
        [
            [100, 120, 3, 2, "Kuranji"],
            [100, 120, 3, 2, "Kuranji"],
            [90, 110, 2, 1, "Pauh"],
            [80, 100, 2, 1, "Pauh"],
            [70, 90, 1, 1, "Nanggalo"],
            [60, 80, 1, 1, "Nanggalo"],
            [50, 70, 1, 1, "Kuranji"],
            [40, 60, 1, 1, "Pauh"],
            [30, 50, 1, 1, "Nanggalo"],
            [20, 40, 1, 1, "Kuranji"],
        ],
        columns=COLUMNS[:-1],
    )
    train_indices, test_indices = split_by_feature_groups(frame, pd.Series(range(len(frame))))
    train_features = set(map(tuple, frame.iloc[train_indices].itertuples(index=False, name=None)))
    test_features = set(map(tuple, frame.iloc[test_indices].itertuples(index=False, name=None)))

    assert train_features.isdisjoint(test_features)


def test_training_artifact_has_compatible_models_and_finite_metrics():
    artifact = train_workbook(make_workbook())

    assert artifact["fitur_berganda"] == COLUMNS[:-1]
    assert artifact["target"] == COLUMNS[-1]
    assert set(artifact["kecamatan_dikenal"]) == {"Kuranji", "Pauh", "Nanggalo"}
    assert set(artifact["rentang_latih"]) == set(COLUMNS[:4])
    assert artifact["ringkasan_pelatihan"]["clean"] == 48
    assert artifact["ringkasan_pelatihan"]["train"] + artifact["ringkasan_pelatihan"]["test"] == 48
    metrics = artifact["ringkasan_pelatihan"]["metrics"]
    assert [item["name"] for item in metrics] == ["Regresi Linier Sederhana", "Regresi Linier Berganda"]
    assert all(item[key] for item in metrics for key in ("mae", "mse", "rmse", "r2"))
    assert all(
        np.isfinite(value)
        for model_metrics in artifact["metrik_evaluasi_numerik"].values()
        for value in model_metrics.values()
    )

    predictor = PricePredictor(artifact)
    assert np.isfinite(predictor.predict({
        "luas_bangunan": 100,
        "luas_tanah": 120,
        "kamar_tidur": 3,
        "kamar_mandi": 2,
        "kecamatan": "Kuranji",
    })["prediksi_rupiah"])


def test_training_rejects_too_few_clean_rows():
    with pytest.raises(TrainingError, match="30 baris bersih"):
        train_workbook(make_workbook(12))


def test_training_rejects_data_without_enough_feature_groups():
    book = Workbook()
    sheet = book.active
    sheet.title = "Data"
    sheet.append(COLUMNS)
    for index in range(36):
        sheet.append([100, 120, 3, 2, "Kuranji", 500_000_000 + index])
    output = BytesIO()
    book.save(output)

    with pytest.raises(TrainingError, match="kombinasi fitur"):
        train_workbook(output.getvalue())
