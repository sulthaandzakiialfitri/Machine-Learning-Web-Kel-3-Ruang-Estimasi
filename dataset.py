"""Pemeriksaan workbook listing tanpa mengubah model aktif."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import hashlib

import numpy as np
import pandas as pd


COLUMNS = ["LB (m²)", "LT (m²)", "KT", "KM", "Kecamatan", "Harga Jual (Rp)"]
NUMERIC_COLUMNS = ["LB (m²)", "LT (m²)", "KT", "KM", "Harga Jual (Rp)"]
PRICE_BUCKETS = [
    (0, 500_000_000, "Di bawah Rp500 juta"),
    (500_000_000, 1_000_000_000, "Rp500 juta–1 miliar"),
    (1_000_000_000, 2_000_000_000, "Rp1–2 miliar"),
    (2_000_000_000, 4_000_000_000, "Rp2–4 miliar"),
    (4_000_000_000, 8_000_000_000, "Rp4–8 miliar"),
    (8_000_000_000, float("inf"), "Rp8 miliar ke atas"),
]


class DatasetError(Exception):
    """Workbook tidak dapat diperiksa."""


@dataclass
class DatasetReport:
    initial: int
    incomplete: int
    invalid: int
    duplicates: int
    clean: int
    districts: int
    preview: list[dict]
    prices: list[float]


def parse_workbook(content: bytes) -> tuple[DatasetReport, pd.DataFrame]:
    if not content:
        raise DatasetError("File Excel kosong.")
    try:
        source = pd.read_excel(BytesIO(content), sheet_name="Data", engine="openpyxl")
    except ValueError as exc:
        if "Worksheet named" in str(exc):
            raise DatasetError("Sheet 'Data' tidak ditemukan.") from exc
        raise DatasetError("File Excel tidak dapat dibaca.") from exc
    except Exception as exc:
        raise DatasetError("File Excel rusak atau bukan workbook .xlsx yang valid.") from exc

    missing = [column for column in COLUMNS if column not in source.columns]
    if missing:
        raise DatasetError("Kolom wajib tidak ditemukan: " + ", ".join(missing))
    if source.empty:
        raise DatasetError("Sheet 'Data' tidak memiliki baris data.")

    data = source[COLUMNS].copy()
    for column in NUMERIC_COLUMNS:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data["Kecamatan"] = data["Kecamatan"].astype("string").str.strip()
    data.loc[data["Kecamatan"] == "", "Kecamatan"] = pd.NA

    initial = len(data)
    complete = data.dropna(subset=COLUMNS).copy()
    incomplete = initial - len(complete)
    numeric = complete[NUMERIC_COLUMNS].to_numpy(dtype=float)
    valid = np.isfinite(numeric).all(axis=1)
    valid &= (complete["LB (m²)"].to_numpy() > 0)
    valid &= (complete["LT (m²)"].to_numpy() > 0)
    valid &= (complete["Harga Jual (Rp)"].to_numpy() > 0)
    for column in ("KT", "KM"):
        rooms = complete[column].to_numpy(dtype=float)
        valid &= (rooms >= 0) & (rooms % 1 == 0)
    valid_rows = complete.loc[valid].copy()
    invalid = len(complete) - len(valid_rows)
    cleaned = valid_rows.drop_duplicates(subset=COLUMNS).reset_index(drop=True)
    duplicates = len(valid_rows) - len(cleaned)

    report = DatasetReport(
        initial=initial,
        incomplete=incomplete,
        invalid=invalid,
        duplicates=duplicates,
        clean=len(cleaned),
        districts=int(cleaned["Kecamatan"].nunique()),
        preview=cleaned.head(10).to_dict(orient="records"),
        prices=cleaned["Harga Jual (Rp)"].astype(float).tolist(),
    )
    return report, cleaned


def inspect_workbook(content: bytes) -> DatasetReport:
    report, _ = parse_workbook(content)
    return report


def price_distribution(prices: list[float]) -> list[dict]:
    values = np.asarray(prices, dtype=float)
    counts = [int(((values >= low) & (values < high)).sum()) for low, high, _ in PRICE_BUCKETS]
    maximum = max(counts) or 1
    return [
        {"label": label, "count": count, "width": round(100 * count / maximum, 1)}
        for (_, _, label), count in zip(PRICE_BUCKETS, counts)
    ]


def training_distribution(path: Path, expected_sha256: str) -> list[dict] | None:
    try:
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest().lower() != expected_sha256.lower():
            return None
        report = inspect_workbook(content)
        if report.clean != 239:
            return None
    except (OSError, DatasetError):
        return None
    return price_distribution(report.prices)
