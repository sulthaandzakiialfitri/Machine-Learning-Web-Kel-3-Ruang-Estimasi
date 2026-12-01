"""Metadata tetap dari notebook dan dataset yang melatih artefak aktif."""

from pathlib import Path


SOURCE_DATASET = Path(__file__).resolve().parent.parent / "Document" / "Data Penjualan Perumahan Kota Padang 300 data.xlsx"
SOURCE_SHA256 = "cc9819595357451ae0b73252f6a49ae06d68c41d0c125e9647f142ff435fbb26"
TRAINING_SUMMARY = {
    "initial": 311,
    "duplicates": 72,
    "clean": 239,
    "districts": 11,
    "train": 191,
    "test": 48,
    "metrics": [
        {"name": "Regresi Linier Sederhana", "mae": "Rp502.616.753", "mse": "7,723 × 10¹⁷ Rp²", "rmse": "Rp878.801.106", "r2": "0,6470"},
        {"name": "Regresi Linier Berganda", "mae": "Rp609.890.441", "mse": "7,549 × 10¹⁷ Rp²", "rmse": "Rp868.844.999", "r2": "0,6550"},
    ],
}
