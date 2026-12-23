"""Initialisation sécurisée : compte admin par défaut, paramètres et versions ML."""
from datetime import datetime, timezone
import json
from pathlib import Path
from sqlalchemy.orm import Session

from .config import settings
from .models import AppSetting, ModelVersion, User
from .security import hash_password

METRICS_PATH = Path(__file__).with_name("model_metrics.json")


def get_setting(db: Session, key: str, default: str = "") -> str:
    row = db.query(AppSetting).filter(AppSetting.setting_key == key).first()
    return row.setting_value if row else default


def set_setting(db: Session, key: str, value: str) -> AppSetting:
    row = db.query(AppSetting).filter(AppSetting.setting_key == key).first()
    if row:
        row.setting_value = value
    else:
        row = AppSetting(setting_key=key, setting_value=value)
        db.add(row)
    return row


def sync_ml_version_from_disk(db: Session) -> None:
    """Synchronise les métriques réelles sauvegardées par train.py dans model_versions."""
    if not METRICS_PATH.exists():
        return
    try:
        payload = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return

    version = payload.get("version")
    if not version:
        return

    existing = db.query(ModelVersion).filter(ModelVersion.version == version).first()
    if existing:
        return

    db.query(ModelVersion).update({ModelVersion.is_active: False})
    trained_raw = payload.get("trained_at")
    try:
        trained_dt = datetime.fromisoformat(trained_raw) if trained_raw else datetime.now(timezone.utc)
    except ValueError:
        trained_dt = datetime.now(timezone.utc)

    eda = payload.get("eda", {})
    record = ModelVersion(
        version=version,
        algorithm=payload.get("algorithm", "RandomForestClassifier"),
        hyperparameters_json=json.dumps(payload.get("hyperparameters", {}), ensure_ascii=False),
        metrics_json=json.dumps(payload.get("metrics", {}), ensure_ascii=False),
        eda_json=json.dumps(eda, ensure_ascii=False),
        dataset_name=eda.get("dataset_name", "creditcard.csv"),
        sample_count=int(eda.get("cleaned_rows", 0)),
        is_active=True,
        trained_at=trained_dt,
    )
    db.add(record)


def seed_initial_data(db: Session) -> None:
    """Crée le compte admin initial et les réglages de base s'ils n'existent pas."""
    admin_exists = db.query(User).filter(User.role == "admin").first()
    if not admin_exists:
        admin = User(
            name=settings.admin_name,
            email=settings.admin_email,
            password_hash=hash_password(settings.admin_password),
            role="admin",
            is_active=True,
        )
        db.add(admin)

    if db.query(AppSetting).filter(AppSetting.setting_key == "allow_registration").first() is None:
        db.add(
            AppSetting(
                setting_key="allow_registration",
                setting_value="true" if settings.allow_public_registration else "false",
            )
        )

    sync_ml_version_from_disk(db)
    db.commit()

