"""Aplikasi Flask untuk estimasi harga penawaran rumah Kota Padang."""

from pathlib import Path
import os
import pickle
import tempfile
from threading import Lock

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from dataset import COLUMNS, DatasetError, inspect_workbook, training_distribution
from predictor import InputValidationError, InvalidPrediction, ModelUnavailable, PricePredictor
from training import TrainingError, train_workbook
from training_summary import SOURCE_DATASET, SOURCE_SHA256, TRAINING_SUMMARY


DEFAULT_MODEL_PATH = Path(__file__).resolve().parent / "models" / "model_prediksi_harga_rumah_padang.pkl"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def _save_model_atomically(model_path: Path, artifact: dict) -> None:
    """Simpan artefak utuh sebelum mengganti file model aktif."""
    model_path = Path(model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=model_path.parent,
            prefix=f".{model_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            pickle.dump(artifact, handle, protocol=pickle.HIGHEST_PROTOCOL)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, model_path)
    except Exception:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise


def create_app(model_path: Path | None = None) -> Flask:
    app = Flask(__name__)
    active_model_path = Path(model_path or DEFAULT_MODEL_PATH)
    app.config["MAX_CONTENT_LENGTH"] = 11 * 1024 * 1024
    try:
        predictor = PricePredictor.from_file(active_model_path)
        model_error = None
    except ModelUnavailable as exc:
        predictor = None
        model_error = str(exc)
        app.logger.error("Model belum tersedia: %s", model_error)

    app.extensions["price_predictor"] = predictor
    app.extensions["model_path"] = active_model_path
    app.extensions["model_training_lock"] = Lock()
    app.extensions["active_training_summary"] = predictor.training_summary if predictor else None
    app.extensions["active_distribution"] = predictor.distribution if predictor else None

    def dataset_response(report=None, error=None, training_error=None, training_summary=None, status=200):
        return render_template(
            "dataset.html",
            active_page="dataset",
            report=report,
            error=error,
            training_error=training_error,
            training_summary=training_summary,
            columns=COLUMNS,
            model_available=app.extensions["price_predictor"] is not None,
        ), status

    def uploaded_workbook():
        if len(request.files) != 1 or len(request.files.getlist("dataset")) != 1:
            return None, "Unggah tepat satu file .xlsx.", 400
        uploaded = request.files.get("dataset")
        if uploaded is None or not uploaded.filename:
            return None, "Pilih satu file .xlsx.", 400
        if not uploaded.filename.lower().endswith(".xlsx"):
            return None, "Format file harus .xlsx.", 400
        content = uploaded.stream.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            return None, "Ukuran file maksimal 10 MB.", 413
        return content, None, 200

    @app.get("/")
    def index():
        summary = app.extensions["active_training_summary"] or TRAINING_SUMMARY
        distribution = app.extensions["active_distribution"]
        if distribution is None:
            distribution = training_distribution(SOURCE_DATASET, SOURCE_SHA256)
        return render_template(
            "index.html",
            active_page="dashboard",
            summary=summary,
            distribution=distribution,
            model_available=app.extensions["price_predictor"] is not None,
        )

    @app.get("/dataset")
    def dataset_page():
        return dataset_response()

    @app.post("/dataset/upload")
    def upload_dataset():
        content, error, status = uploaded_workbook()
        if error:
            return dataset_response(error=error, status=status)
        try:
            report = inspect_workbook(content)
        except DatasetError as exc:
            return dataset_response(error=str(exc), status=400)
        return dataset_response(report=report)

    @app.post("/dataset/retrain")
    def retrain_dataset():
        content, error, status = uploaded_workbook()
        if error:
            return dataset_response(training_error=f"{error} Model aktif tetap tidak berubah.", status=status)
        try:
            report = inspect_workbook(content)
        except DatasetError as exc:
            return dataset_response(training_error=f"{exc} Model aktif tetap tidak berubah.", status=400)

        with app.extensions["model_training_lock"]:
            try:
                artifact = train_workbook(content)
                candidate = PricePredictor(artifact)
                _save_model_atomically(app.extensions["model_path"], artifact)
            except TrainingError as exc:
                return dataset_response(
                    report=report,
                    training_error=f"{exc} Model aktif tetap tidak berubah.",
                    status=422,
                )
            except (ModelUnavailable, OSError) as exc:
                app.logger.exception("Model baru tidak dapat disimpan atau diaktifkan")
                if isinstance(exc, OSError):
                    training_error = (
                        f"Model baru tidak dapat disimpan: {exc}. "
                        "Periksa izin tulis folder model dan ruang penyimpanan, lalu coba lagi. "
                        "Model aktif tetap tidak berubah."
                    )
                else:
                    training_error = (
                        f"Model baru tidak dapat dimuat: {exc}. "
                        "Periksa kompatibilitas artefak dengan aplikasi. Model aktif tetap tidak berubah."
                    )
                return dataset_response(
                    report=report,
                    training_error=training_error,
                    status=500,
                )
            except Exception:
                app.logger.exception("Pelatihan ulang gagal")
                return dataset_response(
                    report=report,
                    training_error="Pelatihan gagal diproses. Periksa dataset, lalu coba lagi. Model aktif tetap tidak berubah.",
                    status=500,
                )

            app.extensions["price_predictor"] = candidate
            app.extensions["active_training_summary"] = candidate.training_summary
            app.extensions["active_distribution"] = candidate.distribution

        return dataset_response(report=report, training_summary=candidate.training_summary)

    @app.errorhandler(RequestEntityTooLarge)
    def upload_too_large(exc):
        if request.endpoint == "retrain_dataset":
            return dataset_response(
                training_error="Ukuran file maksimal 10 MB. Model aktif tetap tidak berubah.",
                status=413,
            )
        return dataset_response(error="Ukuran file maksimal 10 MB.", status=413)

    @app.get("/prediksi")
    def prediction_page():
        predictor = app.extensions["price_predictor"]
        return render_template(
            "prediction.html",
            active_page="prediction",
            districts=predictor.districts if predictor else [],
            model_available=predictor is not None,
            model_error=model_error,
        )

    @app.get("/tentang-kami")
    def about_page():
        return render_template("about.html", active_page="about")

    @app.post("/api/predict")
    def predict():
        predictor = app.extensions["price_predictor"]
        if predictor is None:
            return jsonify({"pesan": "Model belum tersedia. Periksa file dan versi scikit-learn."}), 503
        try:
            return jsonify(predictor.predict(request.get_json(silent=True)))
        except InputValidationError as exc:
            return jsonify({"kesalahan": exc.errors}), 422
        except InvalidPrediction as exc:
            app.logger.error("Hasil mentah model tidak layak: %r", exc.raw_value)
            return jsonify({"pesan": "Model menghasilkan harga yang tidak layak ditampilkan."}), 500
        except Exception:
            app.logger.exception("Prediksi gagal")
            return jsonify({"pesan": "Prediksi gagal diproses. Coba lagi nanti."}), 500

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=False)
