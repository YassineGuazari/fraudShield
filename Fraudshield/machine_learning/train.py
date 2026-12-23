"""Pipeline Machine Learning FraudShield : EDA, nettoyage, rééquilibrage, Random Forest, tuning et évaluation."""
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from imblearn.over_sampling import RandomOverSampler
from imblearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold, train_test_split

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATASET_PATH = BASE_DIR / "dataset" / "creditcard.csv"
DEFAULT_MODEL_OUT = BASE_DIR.parent / "backend" / "app" / "fraud_model.joblib"
DEFAULT_METRICS_OUT = BASE_DIR.parent / "backend" / "app" / "model_metrics.json"

FEATURE_COLUMNS = ["Time"] + [f"V{i}" for i in range(1, 29)] + ["Amount"]
REQUIRED_COLUMNS = FEATURE_COLUMNS + ["Class"]


def load_and_clean_dataset(csv_path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Charge le dataset Kaggle, nettoie doublons/NaN et calcule le résumé EDA."""
    if not csv_path.exists():
        raise FileNotFoundError(
            f"Dataset introuvable : {csv_path}. Téléchargez creditcard.csv depuis Kaggle "
            "(mlg-ulb/creditcardfraud) et placez-le dans machine_learning/dataset/creditcard.csv."
        )

    raw_df = pd.read_csv(csv_path)
    missing_cols = set(REQUIRED_COLUMNS) - set(raw_df.columns)
    if missing_cols:
        raise ValueError(f"Colonnes manquantes dans le dataset : {sorted(missing_cols)}")

    raw_rows = int(len(raw_df))
    df = raw_df[REQUIRED_COLUMNS].copy()

    # Conversion numérique stricte et nettoyage
    for col in REQUIRED_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    na_rows = int(df.isna().any(axis=1).sum())
    df = df.dropna()

    before_dedup = len(df)
    df = df.drop_duplicates()
    duplicates_removed = int(before_dedup - len(df))

    df["Class"] = df["Class"].astype(int)
    fraud_df = df[df["Class"] == 1]
    normal_df = df[df["Class"] == 0]

    eda_summary = {
        "dataset_name": csv_path.name,
        "raw_rows": raw_rows,
        "cleaned_rows": int(len(df)),
        "missing_rows_removed": na_rows,
        "duplicates_removed": duplicates_removed,
        "normal_count": int(len(normal_df)),
        "fraud_count": int(len(fraud_df)),
        "fraud_ratio_pct": round(float(len(fraud_df) / len(df) * 100), 4) if len(df) else 0.0,
        "amount_mean": round(float(df["Amount"].mean()), 2) if len(df) else 0.0,
        "amount_median": round(float(df["Amount"].median()), 2) if len(df) else 0.0,
        "amount_max": round(float(df["Amount"].max()), 2) if len(df) else 0.0,
        "amount_fraud_mean": round(float(fraud_df["Amount"].mean()), 2) if len(fraud_df) else 0.0,
        "amount_normal_mean": round(float(normal_df["Amount"].mean()), 2) if len(normal_df) else 0.0,
    }
    return df, eda_summary


def train_and_evaluate(
    df: pd.DataFrame,
    *,
    tune_hyperparameters: bool = True,
    n_iter: int = 6,
    cv_splits: int = 3,
    random_state: int = 42,
) -> tuple[Any, dict[str, Any]]:
    """Sépare Train/Test, rééquilibre, optimise et évalue un RandomForestClassifier."""
    X = df[FEATURE_COLUMNS]
    y = df["Class"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=random_state
    )

    base_pipeline = Pipeline(
        [
            ("balance", RandomOverSampler(random_state=random_state)),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=200,
                    max_depth=14,
                    min_samples_split=4,
                    class_weight="balanced_subsample",
                    n_jobs=-1,
                    random_state=random_state,
                ),
            ),
        ]
    )

    if tune_hyperparameters and int(y_train.sum()) >= cv_splits:
        param_distributions = {
            "classifier__n_estimators": [150, 200, 250, 300],
            "classifier__max_depth": [10, 12, 16, None],
            "classifier__min_samples_split": [2, 4, 6],
            "classifier__min_samples_leaf": [1, 2, 4],
            "classifier__class_weight": ["balanced", "balanced_subsample"],
        }
        cv = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=random_state)
        search = RandomizedSearchCV(
            base_pipeline,
            param_distributions=param_distributions,
            n_iter=n_iter,
            scoring="average_precision",
            cv=cv,
            n_jobs=-1,
            random_state=random_state,
            verbose=1,
        )
        search.fit(X_train, y_train)
        best_model = search.best_estimator_
        best_params = {
            k.replace("classifier__", ""): v for k, v in search.best_params_.items()
        }
        cv_best_pr_auc = round(float(search.best_score_), 6)
    else:
        base_pipeline.fit(X_train, y_train)
        best_model = base_pipeline
        rf = best_model.named_steps["classifier"]
        best_params = {
            "n_estimators": rf.n_estimators,
            "max_depth": rf.max_depth,
            "min_samples_split": rf.min_samples_split,
            "min_samples_leaf": rf.min_samples_leaf,
            "class_weight": rf.class_weight,
        }
        cv_best_pr_auc = None

    proba = best_model.predict_proba(X_test)[:, 1]
    preds = (proba >= 0.5).astype(int)

    cm = confusion_matrix(y_test, preds, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))

    rf_estimator = best_model.named_steps["classifier"]
    importances = sorted(
        (
            {"feature": feat, "importance": round(float(imp), 6)}
            for feat, imp in zip(FEATURE_COLUMNS, rf_estimator.feature_importances_)
        ),
        key=lambda item: item["importance"],
        reverse=True,
    )

    metrics = {
        "accuracy": round(float(accuracy_score(y_test, preds)), 6),
        "precision": round(float(precision_score(y_test, preds, zero_division=0)), 6),
        "recall": round(float(recall_score(y_test, preds, zero_division=0)), 6),
        "f1_score": round(float(f1_score(y_test, preds, zero_division=0)), 6),
        "roc_auc": round(float(roc_auc_score(y_test, proba)), 6) if len(np.unique(y_test)) > 1 else 0.0,
        "pr_auc": round(float(average_precision_score(y_test, proba)), 6) if len(np.unique(y_test)) > 1 else 0.0,
        "cv_best_pr_auc": cv_best_pr_auc,
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "test_frauds": int(y_test.sum()),
        "classification_report": classification_report(y_test, preds, digits=4, zero_division=0),
        "top_features": importances[:10],
    }

    report = {
        "version": f"rf-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        "algorithm": "RandomForestClassifier (imblearn RandomOverSampler)",
        "hyperparameters": best_params,
        "metrics": metrics,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    return best_model, report


def save_artifacts(
    model: Any,
    report: dict[str, Any],
    eda_summary: dict[str, Any],
    *,
    model_out: Path = DEFAULT_MODEL_OUT,
    metrics_out: Path = DEFAULT_METRICS_OUT,
) -> dict[str, Any]:
    """Sauvegarde le modèle entraîné et ses métriques réelles d'évaluation."""
    model_out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_out)

    full_payload = {**report, "eda": eda_summary}
    metrics_out.write_text(json.dumps(full_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return full_payload


def main() -> None:
    print("=== FraudShield ML Pipeline ===")
    df, eda = load_and_clean_dataset(DEFAULT_DATASET_PATH)
    print(f"Dataset nettoyé : {eda['cleaned_rows']} lignes ({eda['fraud_count']} fraudes, {eda['fraud_ratio_pct']}%)")
    model, report = train_and_evaluate(df, tune_hyperparameters=True)
    payload = save_artifacts(model, report, eda)
    m = payload["metrics"]
    print(m["classification_report"])
    print(
        f"Accuracy={m['accuracy']} | Precision={m['precision']} | Recall={m['recall']} | "
        f"F1={m['f1_score']} | ROC-AUC={m['roc_auc']} | PR-AUC={m['pr_auc']}"
    )
    print(f"Modèle sauvegardé : {DEFAULT_MODEL_OUT}")
    print(f"Métriques sauvegardées : {DEFAULT_METRICS_OUT}")


if __name__ == "__main__":
    main()
