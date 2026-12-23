"""Tests unitaires, API, sécurité RBAC, exports et ML du backend FraudShield."""
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

# Base SQLite isolée pour les tests
_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_TMP_DIR.name) / 'test_api.db').as_posix()}"
os.environ["ADMIN_EMAIL"] = "admin@fraudshield.local"
os.environ["ADMIN_PASSWORD"] = "FraudShield!Admin2026"
os.environ["RATE_LIMIT_AUTH_MAX"] = "100"

from app.database import engine  # noqa: E402
from app.main import app, service  # noqa: E402
from app.security import hash_password, rate_limiter, verify_password  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    engine.dispose()
    _TMP_DIR.cleanup()


def _login(client: TestClient, email: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_password_hashing():
    hashed = hash_password("SecurePass!2026")
    assert hashed != "SecurePass!2026"
    assert verify_password("SecurePass!2026", hashed)
    assert not verify_password("WrongPass", hashed)


def test_protected_routes_require_jwt(client: TestClient):
    assert client.get("/api/dashboard/stats").status_code == 401
    assert client.get("/api/transactions").status_code == 401
    assert client.get("/api/alerts").status_code == 401


def test_admin_login_rbac_and_registration_policy(client: TestClient):
    rate_limiter.reset()
    # Inscription bloquée par défaut
    reg_blocked = client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": "blocked@test.com", "password": "Password123!"},
    )
    assert reg_blocked.status_code == 403

    admin_token = _login(client, "admin@fraudshield.local", "FraudShield!Admin2026")
    headers = _auth_header(admin_token)

    # Création d'un compte analyste par l'admin
    created = client.post(
        "/api/admin/users",
        headers=headers,
        json={
            "name": "Analyst One",
            "email": "analyst@fraudshield.local",
            "password": "AnalystPass!2026",
            "role": "analyst",
        },
    )
    assert created.status_code == 201
    assert created.json()["role"] == "analyst"

    # Analyste ne peut pas accéder aux routes admin
    analyst_token = _login(client, "analyst@fraudshield.local", "AnalystPass!2026")
    forbidden = client.get("/api/admin/users", headers=_auth_header(analyst_token))
    assert forbidden.status_code == 403

    # Admin active l'inscription publique puis un analyste peut s'inscrire
    assert client.put(
        "/api/admin/settings", headers=headers, json={"allow_registration": True}
    ).status_code == 200
    reg_ok = client.post(
        "/api/auth/register",
        json={"name": "Public Analyst", "email": "public@fraudshield.local", "password": "Password123!"},
    )
    assert reg_ok.status_code == 201
    assert reg_ok.json()["user"]["role"] == "analyst"


def test_predict_csv_alerts_reports_and_exports(client: TestClient):
    rate_limiter.reset()
    token = _login(client, "admin@fraudshield.local", "FraudShield!Admin2026")
    headers = _auth_header(token)

    # Prédiction manuelle (30 variables passées explicitement)
    v_vec = [0.1 * i for i in range(1, 29)]
    pred_res = client.post(
        "/api/transactions/predict",
        headers=headers,
        json={
            "time": 7200,
            "amount": 6400.0,
            "features": v_vec,
            "merchant": "Offshore Crypto Wire",
            "channel": "Crypto / International",
            "country": "Hors zone / À risque",
        },
    )
    assert pred_res.status_code == 200
    body = pred_res.json()
    assert body["prediction"] == "FRAUDE"
    assert body["alert_id"] is not None
    assert len(body["features"]) == 28

    # Vérification alerte créée avec statut "Nouvelle" -> "En cours" -> "Résolue"
    alerts = client.get("/api/alerts", headers=headers).json()
    assert len(alerts) >= 1
    alert_id = body["alert_id"]
    upd = client.put(
        f"/api/alerts/{alert_id}/status",
        headers=headers,
        json={"status": "Résolue", "analyst_note": "Vérifiée avec le titulaire"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "Résolue"
    assert upd.json()["analyst_note"] == "Vérifiée avec le titulaire"

    # Import CSV valide + rejet CSV invalide
    bad_csv = client.post(
        "/api/transactions/upload",
        headers=headers,
        files={"file": ("bad.csv", b"WrongCol\n10\n", "text/csv")},
    )
    assert bad_csv.status_code == 400

    good_csv = (
        "Time," + ",".join(f"V{i}" for i in range(1, 29)) + ",Amount\n"
        + "1200," + ",".join("0.0" for _ in range(28)) + ",45.50\n"
        + "3600," + ",".join("1.5" for _ in range(28)) + ",5200.00\n"
    ).encode("utf-8")
    ok_csv = client.post(
        "/api/transactions/upload",
        headers=headers,
        files={"file": ("valid.csv", good_csv, "text/csv")},
    )
    assert ok_csv.status_code == 200
    assert ok_csv.json()["count"] == 2

    # Pagination et détail
    page_res = client.get("/api/transactions?page=1&page_size=2", headers=headers)
    assert page_res.status_code == 200
    assert page_res.json()["total"] >= 3
    assert len(page_res.json()["items"]) == 2

    # Exports CSV, Excel, PDF
    assert client.get("/api/transactions/export?format=csv", headers=headers).status_code == 200
    xlsx_res = client.get("/api/transactions/export?format=xlsx", headers=headers)
    assert xlsx_res.status_code == 200
    assert xlsx_res.content[:2] == b"PK"

    pdf_res = client.get("/api/reports/export?format=pdf&period=daily", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    # Audit logs présents
    logs = client.get("/api/admin/audit-logs", headers=headers).json()
    assert logs["total"] >= 3


def test_ml_mode_strict_validation_with_real_trained_model(client: TestClient, tmp_path: Path):
    """Vérifie que lorsqu'un modèle Random Forest est chargé, les 28 variables V1–V28 sont strictement exigées."""
    import sys

    ml_dir = Path(__file__).resolve().parents[2] / "machine_learning"
    if str(ml_dir) not in sys.path:
        sys.path.insert(0, str(ml_dir))
    from train import FEATURE_COLUMNS, save_artifacts, train_and_evaluate

    rng = np.random.default_rng(7)
    n_norm, n_fraud = 80, 12
    norm_x = rng.normal(0, 1, size=(n_norm, 28))
    fraud_x = rng.normal(3.0, 1.0, size=(n_fraud, 28))
    rows = np.vstack(
        [
            np.column_stack([rng.uniform(0, 50000, n_norm), norm_x, rng.uniform(5, 300, n_norm), np.zeros(n_norm)]),
            np.column_stack([rng.uniform(0, 50000, n_fraud), fraud_x, rng.uniform(500, 4000, n_fraud), np.ones(n_fraud)]),
        ]
    )
    df = pd.DataFrame(rows, columns=[*FEATURE_COLUMNS, "Class"])
    model, report = train_and_evaluate(df, tune_hyperparameters=False)

    model_file = tmp_path / "test_model.joblib"
    metrics_file = tmp_path / "test_metrics.json"
    save_artifacts(
        model,
        report,
        {"dataset_name": "fixture", "cleaned_rows": len(df)},
        model_out=model_file,
        metrics_out=metrics_file,
    )

    orig_path = service.model_path
    try:
        service.model_path = model_file
        assert service.reload_model() is True

        token = _login(client, "admin@fraudshield.local", "FraudShield!Admin2026")
        headers = _auth_header(token)

        # Sans V1-V28 -> doit échouer (pas d'heuristique en mode ML)
        missing_v = client.post(
            "/api/transactions/predict",
            headers=headers,
            json={"time": 100, "amount": 250.0},
        )
        assert missing_v.status_code == 400

        # Avec 28 variables -> prédiction réelle par Random Forest
        valid_ml = client.post(
            "/api/transactions/predict",
            headers=headers,
            json={"time": 100, "amount": 2500.0, "features": [3.0] * 28},
        )
        assert valid_ml.status_code == 200
        assert valid_ml.json()["model_mode"] == "machine_learning"
    finally:
        service.model_path = orig_path
        service.reload_model()
