"""Tests unitaires et d'intégration du pipeline Machine Learning (EDA, nettoyage, Random Forest)."""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ML_DIR = Path(__file__).resolve().parents[2] / "machine_learning"
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

from train import FEATURE_COLUMNS, load_and_clean_dataset, save_artifacts, train_and_evaluate  # noqa: E402


def test_ml_pipeline_load_clean_train_evaluate(tmp_path: Path):
    rng = np.random.default_rng(42)
    n_norm, n_fraud = 100, 15
    norm_feats = rng.normal(0.0, 1.0, size=(n_norm, 28))
    fraud_feats = rng.normal(2.8, 1.1, size=(n_fraud, 28))

    df = pd.DataFrame(
        np.vstack(
            [
                np.column_stack([rng.uniform(0, 86400, n_norm), norm_feats, rng.uniform(5, 250, n_norm), np.zeros(n_norm)]),
                np.column_stack([rng.uniform(0, 86400, n_fraud), fraud_feats, rng.uniform(300, 5000, n_fraud), np.ones(n_fraud)]),
            ]
        ),
        columns=[*FEATURE_COLUMNS, "Class"],
    )
    # Ajoute un doublon pour vérifier le nettoyage
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)

    csv_path = tmp_path / "sample_creditcard.csv"
    df.to_csv(csv_path, index=False)

    cleaned_df, eda = load_and_clean_dataset(csv_path)
    assert eda["duplicates_removed"] == 1
    assert eda["cleaned_rows"] == n_norm + n_fraud

    model, report = train_and_evaluate(cleaned_df, tune_hyperparameters=True, n_iter=2, cv_splits=2)
    m = report["metrics"]
    for key in ("accuracy", "precision", "recall", "f1_score", "roc_auc", "pr_auc", "confusion_matrix"):
        assert key in m
    assert 0.0 <= m["roc_auc"] <= 1.0
    assert 0.0 <= m["pr_auc"] <= 1.0

    model_out = tmp_path / "fraud_model.joblib"
    metrics_out = tmp_path / "model_metrics.json"
    save_artifacts(model, report, eda, model_out=model_out, metrics_out=metrics_out)

    assert model_out.exists()
    saved_json = json.loads(metrics_out.read_text(encoding="utf-8"))
    assert saved_json["metrics"]["roc_auc"] == m["roc_auc"]

