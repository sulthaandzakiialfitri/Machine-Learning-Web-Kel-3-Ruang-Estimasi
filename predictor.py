"""Pemuat artefak dan kalkulator estimasi harga penawaran."""

import math
import pickle
import warnings
from pathlib import Path

import pandas as pd
import sklearn
from sklearn.exceptions import InconsistentVersionWarning


FIELD_COLUMNS = {
    "luas_bangunan": "LB (m²)",
    "luas_tanah": "LT (m²)",
    "kamar_tidur": "KT",
    "kamar_mandi": "KM",
    "kecamatan": "Kecamatan",
}
FIELD_LABELS = {
    "luas_bangunan": "Luas bangunan",
    "luas_tanah": "Luas tanah",
    "kamar_tidur": "Jumlah kamar tidur",
    "kamar_mandi": "Jumlah kamar mandi",
}


class ModelUnavailable(Exception):
    """Artefak model tidak dapat dipakai."""


class InputValidationError(Exception):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("Input tidak valid")


class InvalidPrediction(Exception):
    def __init__(self, raw_value):
        self.raw_value = raw_value
        super().__init__("Hasil model tidak layak ditampilkan")


class PricePredictor:
    def __init__(self, artifact):
        try:
            if not isinstance(artifact, dict):
                raise ValueError("Artefak harus dictionary")
            if artifact["versi_sklearn"] != sklearn.__version__:
                raise ValueError(
                    f"Versi scikit-learn tidak cocok: model {artifact['versi_sklearn']}, "
                    f"aplikasi {sklearn.__version__}"
                )
            self.model = artifact["model_berganda"]
            self.features = list(artifact["fitur_berganda"])
            self.districts = sorted(set(artifact["kecamatan_dikenal"]))
            self.ranges = dict(artifact["rentang_latih"])
            self.training_summary = artifact.get("ringkasan_pelatihan")
            self.distribution = artifact.get("distribusi_harga")
            if not callable(getattr(self.model, "predict", None)):
                raise ValueError("Model berganda tidak memiliki predict")
            if self.features != list(FIELD_COLUMNS.values()) or not self.districts:
                raise ValueError("Metadata fitur atau kecamatan tidak cocok")
            if self.training_summary is not None:
                if not isinstance(self.training_summary, dict) or any(
                    key not in self.training_summary
                    for key in ("initial", "incomplete", "invalid", "duplicates", "clean", "districts", "train", "test", "metrics")
                ):
                    raise ValueError("Ringkasan pelatihan tidak lengkap")
                if not isinstance(self.training_summary["metrics"], list) or len(self.training_summary["metrics"]) != 2:
                    raise ValueError("Metrik pelatihan tidak valid")
            if self.distribution is not None and not isinstance(self.distribution, list):
                raise ValueError("Distribusi harga tidak valid")
            for field in FIELD_LABELS:
                low, high = self.ranges[FIELD_COLUMNS[field]]
                if not (math.isfinite(low) and math.isfinite(high) and low <= high):
                    raise ValueError("Rentang data latih tidak valid")
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ModelUnavailable(f"Metadata model tidak valid: {exc}") from exc

    @classmethod
    def from_file(cls, path: Path):
        path = Path(path)
        if not path.is_file():
            raise ModelUnavailable(f"File model tidak ditemukan: {path}")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", InconsistentVersionWarning)
                with path.open("rb") as handle:
                    artifact = pickle.load(handle)
            return cls(artifact)
        except ModelUnavailable:
            raise
        except Exception as exc:
            raise ModelUnavailable(f"File model tidak dapat dimuat: {exc}") from exc

    def predict(self, payload):
        if not isinstance(payload, dict):
            raise InputValidationError({"form": "Kirim lima input sebagai objek JSON."})

        errors = {}
        values = {}
        for field in FIELD_LABELS:
            raw = payload.get(field)
            label = FIELD_LABELS[field]
            if raw is None or raw == "":
                errors[field] = f"{label} wajib diisi."
                continue
            if type(raw) not in (int, float):
                errors[field] = f"{label} harus berupa angka."
                continue
            try:
                number = float(raw)
            except (ValueError, OverflowError):
                errors[field] = f"{label} harus berupa angka yang valid."
                continue
            if not math.isfinite(number):
                errors[field] = f"{label} harus berupa angka finite."
            elif field in ("luas_bangunan", "luas_tanah") and number <= 0:
                errors[field] = f"{label} harus lebih dari nol."
            elif field in ("kamar_tidur", "kamar_mandi") and (
                number < 0 or not number.is_integer()
            ):
                errors[field] = f"{label} harus bilangan bulat tidak negatif."
            else:
                values[field] = int(number) if field.startswith("kamar_") else number

        district = payload.get("kecamatan")
        if not isinstance(district, str) or not district.strip():
            errors["kecamatan"] = "Kecamatan wajib dipilih."
        elif district.strip() not in self.districts:
            errors["kecamatan"] = "Kecamatan tidak ada dalam dataset."
        else:
            values["kecamatan"] = district.strip()

        if errors:
            raise InputValidationError(errors)

        row = pd.DataFrame(
            [{FIELD_COLUMNS[field]: values[field] for field in FIELD_COLUMNS}],
            columns=self.features,
        )
        raw_prediction = self.model.predict(row)[0]
        try:
            prediction = float(raw_prediction)
        except (TypeError, ValueError, OverflowError) as exc:
            raise InvalidPrediction(raw_prediction) from exc
        if not math.isfinite(prediction) or prediction < 0:
            raise InvalidPrediction(raw_prediction)

        warnings_list = []
        for field, label in FIELD_LABELS.items():
            low, high = self.ranges[FIELD_COLUMNS[field]]
            if not low <= values[field] <= high:
                unit = " m²" if field.startswith("luas_") else ""
                warnings_list.append(
                    f"{label} di luar rentang data latih ({low:g}–{high:g}{unit}). "
                    "Estimasi dapat lebih meleset."
                )
        return {
            "prediksi_rupiah": prediction,
            "peringatan": warnings_list,
            "keterangan": "Estimasi harga penawaran",
        }
