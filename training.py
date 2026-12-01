"""Pelatihan dan evaluasi model regresi dari workbook yang diunggah."""

import math

import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from dataset import COLUMNS, NUMERIC_COLUMNS, DatasetError, parse_workbook, price_distribution


MINIMUM_CLEAN_ROWS = 30
FEATURE_COLUMNS = COLUMNS[:-1]
TARGET_COLUMN = COLUMNS[-1]
SUPER_DIGITS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


class TrainingError(Exception):
    """Dataset bersih tidak cukup untuk evaluasi pelatihan."""


def split_by_feature_groups(X: pd.DataFrame, y: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Bagi data 80:20 tanpa menyebarkan kombinasi fitur identik ke dua bagian."""
    groups = pd.factorize(pd.MultiIndex.from_frame(X))[0]
    if len(np.unique(groups)) < 2:
        raise TrainingError("Dataset perlu sedikitnya dua kombinasi fitur rumah untuk membagi data uji.")
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
    try:
        train_indices, test_indices = next(splitter.split(X, y, groups=groups))
    except ValueError as exc:
        raise TrainingError("Kombinasi fitur tidak cukup untuk membentuk data uji 80:20.") from exc
    if len(test_indices) < 2 or len(train_indices) < 2:
        raise TrainingError("Data uji dan data latih masing-masing memerlukan sedikitnya dua baris.")
    if set(groups[train_indices]).intersection(groups[test_indices]):
        raise TrainingError("Kombinasi fitur identik terdeteksi pada data latih dan data uji.")
    return train_indices, test_indices


def _format_rupiah(value: float) -> str:
    return "Rp" + f"{value:,.0f}".replace(",", ".")


def _format_mse(value: float) -> str:
    mantissa, exponent = f"{value:.3e}".split("e")
    exponent_label = str(int(exponent)).translate(SUPER_DIGITS)
    return f"{mantissa.replace('.', ',')} × 10{exponent_label} Rp²"


def _model_metrics(name: str, actual: pd.Series, predicted: np.ndarray) -> tuple[dict, dict]:
    mse = float(mean_squared_error(actual, predicted))
    numeric = {
        "mae": float(mean_absolute_error(actual, predicted)),
        "mse": mse,
        "rmse": math.sqrt(mse),
        "r2": float(r2_score(actual, predicted)),
    }
    if not all(math.isfinite(value) for value in numeric.values()):
        raise TrainingError("Metrik evaluasi tidak dapat dihitung dari data uji ini.")
    display = {
        "name": name,
        "mae": _format_rupiah(numeric["mae"]),
        "mse": _format_mse(numeric["mse"]),
        "rmse": _format_rupiah(numeric["rmse"]),
        "r2": f"{numeric['r2']:.4f}".replace(".", ","),
    }
    return display, numeric


def _multiple_model() -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            ("kecamatan", OneHotEncoder(handle_unknown="ignore"), ["Kecamatan"]),
        ],
        remainder="passthrough",
    )
    return Pipeline([
        ("pemroses", preprocessor),
        ("regresi", LinearRegression()),
    ])


def train_workbook(content: bytes) -> dict:
    """Evaluasi split kelompok lalu kembalikan artefak fit semua baris bersih."""
    report, data = parse_workbook(content)
    if len(data) < MINIMUM_CLEAN_ROWS:
        raise TrainingError(
            f"Data bersih hanya {len(data)} baris. Pelatihan memerlukan minimal {MINIMUM_CLEAN_ROWS} baris bersih."
        )

    X = data[FEATURE_COLUMNS].copy()
    y = data[TARGET_COLUMN].copy()
    train_indices, test_indices = split_by_feature_groups(X, y)
    X_train, X_test = X.iloc[train_indices], X.iloc[test_indices]
    y_train, y_test = y.iloc[train_indices], y.iloc[test_indices]

    simple_eval = LinearRegression().fit(X_train[["LT (m²)"]], y_train)
    multiple_eval = _multiple_model().fit(X_train, y_train)
    simple_display, simple_numeric = _model_metrics(
        "Regresi Linier Sederhana", y_test, simple_eval.predict(X_test[["LT (m²)"]])
    )
    multiple_display, multiple_numeric = _model_metrics(
        "Regresi Linier Berganda", y_test, multiple_eval.predict(X_test)
    )

    # Refit artefak produksi pada semua baris setelah evaluasi holdout selesai.
    simple_model = LinearRegression().fit(X[["LT (m²)"]], y)
    multiple_model = _multiple_model().fit(X, y)
    summary = {
        "initial": report.initial,
        "incomplete": report.incomplete,
        "invalid": report.invalid,
        "duplicates": report.duplicates,
        "clean": len(data),
        "districts": int(data["Kecamatan"].nunique()),
        "train": len(train_indices),
        "test": len(test_indices),
        "metrics": [simple_display, multiple_display],
    }
    numeric_metrics = {
        "sederhana": simple_numeric,
        "berganda": multiple_numeric,
    }
    numeric_features = NUMERIC_COLUMNS[:-1]
    return {
        "model_sederhana": simple_model,
        "model_berganda": multiple_model,
        "fitur_sederhana": ["LT (m²)"],
        "fitur_berganda": FEATURE_COLUMNS.copy(),
        "target": TARGET_COLUMN,
        "kecamatan_dikenal": sorted(data["Kecamatan"].astype(str).unique().tolist()),
        "rentang_latih": {
            column: (float(X[column].min()), float(X[column].max()))
            for column in numeric_features
        },
        "versi_sklearn": sklearn.__version__,
        "ringkasan_pelatihan": summary,
        "distribusi_harga": price_distribution(report.prices),
        "metrik_evaluasi_numerik": numeric_metrics,
    }
