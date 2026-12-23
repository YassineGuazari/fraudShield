"""API FastAPI FraudShield : Authentification JWT, ML Random Forest, MySQL/SQLAlchemy, Alertes, Rapports et Admin."""
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import io
import json
import math
from typing import Annotated, Any, Optional

import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from .bootstrap import get_setting, seed_initial_data, set_setting
from .config import settings
from .database import SessionLocal, get_db, get_db_backend_name, init_db
from .models import AlertRecord, AuditLog, ModelVersion, PredictionRecord, TransactionRecord, User
from .reports import (
    build_period_summary,
    export_report_pdf,
    export_transactions_csv,
    export_transactions_excel,
)
from .security import (
    create_access_token,
    extract_client_ip,
    get_current_user,
    hash_password,
    log_audit,
    rate_limiter,
    require_admin,
    verify_password,
)
from .service import FraudService

VALID_ALERT_STATUSES = ["Nouvelle", "En cours", "Résolue"]
VALID_ROLES = ["admin", "analyst"]

service = FraudService()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="FraudShield API",
    version="3.0.0",
    description="Plateforme intelligente de détection de fraude bancaire : Random Forest, JWT, MySQL, Alertes et Rapports.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    if request.method != "OPTIONS" and path.startswith("/api/") and path != "/api/health":
        ip = extract_client_ip(request) or "unknown"
        if path == "/api/auth/login":
            allowed = rate_limiter.check(
                f"auth:{ip}", settings.rate_limit_auth_max, settings.rate_limit_window_sec
            )
        else:
            allowed = rate_limiter.check(
                f"api:{ip}", settings.rate_limit_api_max, settings.rate_limit_window_sec
            )
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Trop de requêtes. Veuillez réessayer dans quelques instants."},
            )

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


# ---------- Schémas Pydantic ----------

class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=190)
    password: str = Field(min_length=1, max_length=128)


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=190)
    password: str = Field(min_length=8, max_length=128)


class AdminUserCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=190)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="analyst")


class AdminUserUpdateIn(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class AdminSettingsIn(BaseModel):
    allow_registration: bool


class TransactionIn(BaseModel):
    amount: float = Field(ge=0, le=1_000_000_000)
    time: float = Field(default=0, ge=0)
    features: Optional[list[float]] = None
    merchant: Optional[str] = Field(default=None, max_length=120)
    channel: str = Field(default="Carte en ligne", max_length=60)
    country: str = Field(default="France", max_length=60)


class AlertUpdateIn(BaseModel):
    status: Optional[str] = None
    analyst_note: Optional[str] = Field(default=None, max_length=1000)


# ---------- Sérialiseurs & helpers ----------

def _serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "is_active": bool(user.is_active),
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


def _serialize_transaction(tx: TransactionRecord, include_features: bool = False) -> dict[str, Any]:
    pred = tx.prediction_record
    reasons: list[str] = []
    if pred and pred.reasons_json:
        try:
            reasons = json.loads(pred.reasons_json)
        except json.JSONDecodeError:
            reasons = []

    alert = tx.alert
    data: dict[str, Any] = {
        "id": tx.id,
        "date": tx.transaction_date.isoformat() if tx.transaction_date else None,
        "time": float(tx.tx_time),
        "amount": round(float(tx.amount), 2),
        "merchant": tx.merchant or "Non spécifié",
        "channel": tx.channel,
        "country": tx.country,
        "source": tx.source,
        "prediction": pred.prediction if pred else "NORMALE",
        "probability": round(float(pred.probability), 4) if pred else 0.0,
        "risk_level": pred.risk_level if pred else "Faible",
        "model_mode": pred.model_mode if pred else "demo_rule",
        "reasons": reasons,
        "status": alert.status if alert else "Analysée",
        "alert_id": alert.id if alert else None,
    }
    if include_features:
        try:
            v_list = json.loads(tx.v_features_json) if tx.v_features_json else None
        except json.JSONDecodeError:
            v_list = None
        data["features"] = v_list
    return data


def _serialize_alert(alert: AlertRecord) -> dict[str, Any]:
    tx = alert.transaction
    pred = tx.prediction_record if tx else None
    reasons: list[str] = []
    if pred and pred.reasons_json:
        try:
            reasons = json.loads(pred.reasons_json)
        except json.JSONDecodeError:
            reasons = []
    return {
        "id": alert.id,
        "transaction_id": alert.transaction_id,
        "risk_level": alert.risk_level,
        "fraud_probability": round(float(alert.fraud_probability), 4),
        "description": alert.description,
        "status": alert.status,
        "analyst_note": alert.analyst_note or "",
        "date": alert.created_at.isoformat() if alert.created_at else None,
        "updated_at": alert.updated_at.isoformat() if alert.updated_at else None,
        "amount": round(float(tx.amount), 2) if tx else None,
        "merchant": (tx.merchant or "Non spécifié") if tx else None,
        "channel": tx.channel if tx else None,
        "country": tx.country if tx else None,
        "reasons": reasons,
    }


def _serialize_model_version(mv: ModelVersion) -> dict[str, Any]:
    def _load(raw: str) -> dict:
        try:
            return json.loads(raw or "{}")
        except json.JSONDecodeError:
            return {}

    return {
        "id": mv.id,
        "version": mv.version,
        "algorithm": mv.algorithm,
        "hyperparameters": _load(mv.hyperparameters_json),
        "metrics": _load(mv.metrics_json),
        "eda": _load(mv.eda_json),
        "dataset_name": mv.dataset_name,
        "sample_count": mv.sample_count,
        "is_active": bool(mv.is_active),
        "trained_at": mv.trained_at.isoformat() if mv.trained_at else None,
    }


def _parse_date_bounds(
    start_date: Optional[str], end_date: Optional[str], period: Optional[str]
) -> tuple[Optional[datetime], Optional[datetime]]:
    now = datetime.now(timezone.utc)
    start_dt: Optional[datetime] = None
    end_dt: Optional[datetime] = None

    if period == "today":
        start_dt = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "7d":
        start_dt = now - timedelta(days=7)
    elif period == "30d":
        start_dt = now - timedelta(days=30)

    if start_date:
        try:
            start_dt = datetime.fromisoformat(start_date).replace(
                hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc
            )
        except ValueError:
            raise HTTPException(400, "Date de début invalide (format attendu : YYYY-MM-DD).")
    if end_date:
        try:
            end_dt = datetime.fromisoformat(end_date).replace(
                hour=23, minute=59, second=59, microsecond=999999, tzinfo=timezone.utc
            )
        except ValueError:
            raise HTTPException(400, "Date de fin invalide (format attendu : YYYY-MM-DD).")
    return start_dt, end_dt


def _query_transactions(
    db: Session,
    *,
    search: Optional[str] = None,
    prediction: Optional[str] = None,
    risk_level: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    period: Optional[str] = None,
) -> list[TransactionRecord]:
    start_dt, end_dt = _parse_date_bounds(start_date, end_date, period)
    query = (
        db.query(TransactionRecord)
        .options(joinedload(TransactionRecord.prediction_record), joinedload(TransactionRecord.alert))
    )
    if start_dt:
        query = query.filter(TransactionRecord.transaction_date >= start_dt)
    if end_dt:
        query = query.filter(TransactionRecord.transaction_date <= end_dt)

    rows = query.order_by(desc(TransactionRecord.id)).all()

    filtered: list[TransactionRecord] = []
    q = search.strip().lower().lstrip("#") if search else ""
    for r in rows:
        pred = r.prediction_record
        if prediction and (not pred or pred.prediction != prediction):
            continue
        if risk_level and (not pred or pred.risk_level != risk_level):
            continue
        if q:
            hay = f"{r.id} {r.merchant or ''} {r.channel or ''} {r.country or ''}".lower()
            if q not in hay:
                continue
        filtered.append(r)
    return filtered


def _persist_transaction_with_prediction(
    db: Session,
    *,
    user_id: Optional[int],
    amount: float,
    tx_time: float,
    features: Optional[list[float]],
    merchant: Optional[str],
    channel: str,
    country: str,
    result: dict[str, Any],
    source: str,
) -> TransactionRecord:
    active_model = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).first()
    tx = TransactionRecord(
        user_id=user_id,
        tx_time=tx_time,
        amount=amount,
        v_features_json=json.dumps(features) if features is not None else None,
        merchant=merchant.strip() if merchant else None,
        channel=channel,
        country=country,
        source=source,
    )
    db.add(tx)
    db.flush()

    pred = PredictionRecord(
        transaction_id=tx.id,
        model_version_id=active_model.id if (active_model and result["model_mode"] == "machine_learning") else None,
        prediction=result["prediction"],
        probability=result["probability"],
        risk_level=result["risk_level"],
        model_mode=result["model_mode"],
        reasons_json=json.dumps(result.get("reasons", []), ensure_ascii=False),
    )
    db.add(pred)
    db.flush()

    if result["prediction"] == "FRAUDE":
        reasons_preview = "; ".join(result.get("reasons", [])[:2])
        alert = AlertRecord(
            transaction_id=tx.id,
            risk_level=result["risk_level"],
            fraud_probability=result["probability"],
            description=reasons_preview or "Transaction frauduleuse détectée",
            status="Nouvelle",
            analyst_note="",
        )
        db.add(alert)
        db.flush()

    return tx


# ---------- Routes publiques ----------

@app.get("/")
def root():
    return {"app": "FraudShield", "version": "3.0.0", "status": "online", "docs": "/docs"}


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    return {
        "status": "ok",
        "model_loaded": service.model_loaded,
        "model_mode": "machine_learning" if service.model_loaded else "demo_rule",
        "database": get_db_backend_name(),
        "allow_registration": get_setting(db, "allow_registration", "false") == "true",
    }


@app.get("/api/auth/config")
def auth_config(db: Session = Depends(get_db)):
    return {"allow_registration": get_setting(db, "allow_registration", "false") == "true"}


@app.post("/api/auth/login")
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        log_audit(
            db,
            user_email=email,
            action="LOGIN_FAILED",
            resource_type="auth",
            details="Identifiants invalides",
            ip_address=extract_client_ip(request),
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email ou mot de passe incorrect.")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Ce compte est désactivé.")

    user.last_login_at = datetime.now(timezone.utc)
    log_audit(
        db,
        user=user,
        action="LOGIN_SUCCESS",
        resource_type="auth",
        resource_id=str(user.id),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@app.post("/api/auth/register", status_code=201)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if get_setting(db, "allow_registration", "false") != "true":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="L'inscription publique est désactivée par l'administrateur.",
        )
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Un compte existe déjà avec cet email.")

    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role="analyst",
        is_active=True,
    )
    db.add(user)
    db.flush()
    log_audit(
        db,
        user=user,
        action="USER_REGISTERED",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@app.post("/api/auth/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    log_audit(
        db,
        user=current_user,
        action="LOGOUT",
        resource_type="auth",
        resource_id=str(current_user.id),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {"status": "logged_out"}


@app.get("/api/auth/me")
def me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


# ---------- Dashboard ----------

@app.get("/api/dashboard/stats")
def dashboard_stats(
    start_date: Annotated[Optional[str], Query()] = None,
    end_date: Annotated[Optional[str], Query()] = None,
    period: Annotated[Optional[str], Query()] = "all",
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = _query_transactions(db, start_date=start_date, end_date=end_date, period=period)
    serialized = [_serialize_transaction(r) for r in rows]

    total = len(serialized)
    frauds = sum(1 for x in serialized if x["prediction"] == "FRAUDE")
    normal = total - frauds
    total_volume = round(sum(x["amount"] for x in serialized), 2)
    amount_flagged = round(sum(x["amount"] for x in serialized if x["prediction"] == "FRAUDE"), 2)

    all_alerts = db.query(AlertRecord).options(joinedload(AlertRecord.transaction)).order_by(desc(AlertRecord.id)).all()
    timeline_chrono = list(reversed(serialized[-25:]))
    timeline = [
        {
            "label": f"#{x['id']}",
            "amount": x["amount"],
            "probability": round(x["probability"] * 100, 1),
            "prediction": x["prediction"],
        }
        for x in timeline_chrono
    ]
    frauds_by_period = build_period_summary(serialized, period="daily")[-14:]

    return {
        "total": total,
        "normal": normal,
        "frauds": frauds,
        "fraud_rate": round(frauds / total * 100, 2) if total else 0.0,
        "total_volume": total_volume,
        "amount_flagged": amount_flagged,
        "avg_amount": round(total_volume / total, 2) if total else 0.0,
        "pending_alerts": sum(1 for a in all_alerts if a.status in ("Nouvelle", "En cours")),
        "resolved_alerts": sum(1 for a in all_alerts if a.status == "Résolue"),
        "model_loaded": service.model_loaded,
        "model_mode": "machine_learning" if service.model_loaded else "demo_rule",
        "database": get_db_backend_name(),
        "timeline": timeline,
        "frauds_by_period": frauds_by_period,
        "recent_transactions": serialized[:5],
        "recent_alerts": [_serialize_alert(a) for a in all_alerts[:5]],
    }


# ---------- Détection & Transactions ----------

@app.post("/api/transactions/predict")
def predict(
    tx: TransactionIn,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        result = service.predict(
            tx.amount,
            tx.time,
            tx.features,
            channel=tx.channel,
            country=tx.country,
            merchant=tx.merchant,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    record = _persist_transaction_with_prediction(
        db,
        user_id=current_user.id,
        amount=tx.amount,
        tx_time=tx.time,
        features=tx.features,
        merchant=tx.merchant,
        channel=tx.channel,
        country=tx.country,
        result=result,
        source="manual",
    )
    log_audit(
        db,
        user=current_user,
        action="TRANSACTION_PREDICTED",
        resource_type="transaction",
        resource_id=str(record.id),
        details=f"{result['prediction']} ({result['probability']*100:.1f}%) · {tx.amount}$",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(record)
    return _serialize_transaction(record, include_features=True)


@app.get("/api/transactions")
def list_transactions(
    search: Annotated[Optional[str], Query()] = None,
    prediction: Annotated[Optional[str], Query()] = None,
    risk_level: Annotated[Optional[str], Query()] = None,
    start_date: Annotated[Optional[str], Query()] = None,
    end_date: Annotated[Optional[str], Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = _query_transactions(
        db,
        search=search,
        prediction=prediction,
        risk_level=risk_level,
        start_date=start_date,
        end_date=end_date,
    )
    total = len(rows)
    total_pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size
    items = [_serialize_transaction(r) for r in rows[offset : offset + page_size]]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@app.get("/api/transactions/export")
def export_transactions(
    format: Annotated[str, Query(pattern="^(csv|xlsx)$")] = "csv",
    search: Annotated[Optional[str], Query()] = None,
    prediction: Annotated[Optional[str], Query()] = None,
    risk_level: Annotated[Optional[str], Query()] = None,
    start_date: Annotated[Optional[str], Query()] = None,
    end_date: Annotated[Optional[str], Query()] = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = _query_transactions(
        db,
        search=search,
        prediction=prediction,
        risk_level=risk_level,
        start_date=start_date,
        end_date=end_date,
    )
    items = [_serialize_transaction(r) for r in rows]
    if format == "xlsx":
        content = export_transactions_excel(items)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=fraudshield-transactions.xlsx"},
        )
    content = export_transactions_csv(items)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=fraudshield-transactions.csv"},
    )


@app.get("/api/transactions/{tx_id}")
def get_transaction_detail(
    tx_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx = (
        db.query(TransactionRecord)
        .options(joinedload(TransactionRecord.prediction_record), joinedload(TransactionRecord.alert))
        .filter(TransactionRecord.id == tx_id)
        .first()
    )
    if not tx:
        raise HTTPException(404, "Transaction introuvable.")
    return _serialize_transaction(tx, include_features=True)


@app.post("/api/transactions/upload")
async def upload_csv(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "Veuillez fournir un fichier au format .csv.")

    raw_bytes = await file.read()
    if not raw_bytes.strip():
        raise HTTPException(400, "Le fichier CSV est vide.")

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(400, f"Impossible de lire le CSV : {exc}")

    if df.empty:
        raise HTTPException(400, "Le fichier CSV ne contient aucune ligne de données.")

    required_v_cols = [f"V{i}" for i in range(1, 29)]
    has_all_v = all(col in df.columns for col in required_v_cols)

    if service.model_loaded:
        missing = [c for c in ["Time", *required_v_cols, "Amount"] if c not in df.columns]
        if missing:
            raise HTTPException(
                400,
                f"Colonnes obligatoires manquantes pour le modèle ML : {', '.join(missing[:8])}"
                + ("…" if len(missing) > 8 else ""),
            )
    else:
        if "Amount" not in df.columns or "Time" not in df.columns:
            raise HTTPException(400, "Colonnes obligatoires manquantes : Time et Amount.")

    subset = df.head(5000).copy()
    numeric_cols = ["Time", "Amount", *(required_v_cols if has_all_v else [])]
    for col in numeric_cols:
        converted = pd.to_numeric(subset[col], errors="coerce")
        if converted.isna().any():
            raise HTTPException(400, f"La colonne '{col}' contient des valeurs non numériques ou manquantes.")
        subset[col] = converted

    if (subset["Amount"] < 0).any() or (subset["Time"] < 0).any():
        raise HTTPException(400, "Les colonnes Time et Amount doivent être positives ou nulles.")

    created: list[TransactionRecord] = []
    try:
        for _, row in subset.iterrows():
            amount = float(row["Amount"])
            tx_time = float(row["Time"])
            features = [float(row[c]) for c in required_v_cols] if has_all_v else None
            merchant = str(row["Merchant"]).strip() if "Merchant" in subset.columns and pd.notna(row["Merchant"]) else None
            channel = str(row["Channel"]).strip() if "Channel" in subset.columns and pd.notna(row["Channel"]) else "Carte en ligne"
            country = str(row["Country"]).strip() if "Country" in subset.columns and pd.notna(row["Country"]) else "France"

            result = service.predict(
                amount,
                tx_time,
                features,
                channel=channel,
                country=country,
                merchant=merchant,
            )
            tx_rec = _persist_transaction_with_prediction(
                db,
                user_id=current_user.id,
                amount=amount,
                tx_time=tx_time,
                features=features,
                merchant=merchant,
                channel=channel,
                country=country,
                result=result,
                source="csv_import",
            )
            created.append(tx_rec)

        log_audit(
            db,
            user=current_user,
            action="CSV_IMPORTED",
            resource_type="transaction_batch",
            details=f"{file.filename} · {len(created)} lignes analysées",
            ip_address=extract_client_ip(request),
        )
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc))
    except Exception as exc:
        db.rollback()
        raise HTTPException(400, f"Erreur lors du traitement CSV : {exc}")

    for rec in created:
        db.refresh(rec)

    serialized = [_serialize_transaction(r) for r in reversed(created)]
    frauds = sum(1 for item in serialized if item["prediction"] == "FRAUDE")
    total_amount = round(sum(item["amount"] for item in serialized), 2)
    return {
        "count": len(serialized),
        "frauds": frauds,
        "normal": len(serialized) - frauds,
        "fraud_rate": round(frauds / len(serialized) * 100, 2) if serialized else 0.0,
        "total_amount": total_amount,
        "results": serialized,
    }


# ---------- Alertes ----------

@app.get("/api/alerts")
def get_alerts(
    status: Annotated[Optional[str], Query()] = None,
    risk_level: Annotated[Optional[str], Query()] = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(AlertRecord).options(
        joinedload(AlertRecord.transaction).joinedload(TransactionRecord.prediction_record)
    )
    if status and status in VALID_ALERT_STATUSES:
        query = query.filter(AlertRecord.status == status)
    if risk_level and risk_level in ("Faible", "Moyen", "Élevé"):
        query = query.filter(AlertRecord.risk_level == risk_level)
    rows = query.order_by(desc(AlertRecord.id)).all()
    return [_serialize_alert(a) for a in rows]


@app.put("/api/alerts/{alert_id}/status")
def update_alert(
    alert_id: int,
    request: Request,
    status_param: Annotated[Optional[str], Query(alias="status")] = None,
    payload: Optional[AlertUpdateIn] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = (
        db.query(AlertRecord)
        .options(joinedload(AlertRecord.transaction).joinedload(TransactionRecord.prediction_record))
        .filter(AlertRecord.id == alert_id)
        .first()
    )
    if not item:
        raise HTTPException(404, "Alerte introuvable")

    new_status = payload.status if (payload and payload.status is not None) else status_param
    if new_status is not None:
        if new_status not in VALID_ALERT_STATUSES:
            raise HTTPException(400, f"Statut invalide. Valeurs acceptées : {', '.join(VALID_ALERT_STATUSES)}")
        item.status = new_status
    if payload and payload.analyst_note is not None:
        item.analyst_note = payload.analyst_note.strip()

    item.assigned_to = current_user.id
    item.updated_at = datetime.now(timezone.utc)
    log_audit(
        db,
        user=current_user,
        action="ALERT_UPDATED",
        resource_type="alert",
        resource_id=str(item.id),
        details=f"Statut={item.status}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(item)
    return _serialize_alert(item)


# ---------- Machine Learning ----------

@app.get("/api/ml/info")
def ml_info(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    versions = db.query(ModelVersion).order_by(desc(ModelVersion.id)).all()
    active = next((v for v in versions if v.is_active), None)
    return {
        "model_loaded": service.model_loaded,
        "model_mode": "machine_learning" if service.model_loaded else "demo_rule",
        "active_version": _serialize_model_version(active) if active else None,
        "versions": [_serialize_model_version(v) for v in versions],
    }


# ---------- Rapports & Analyses ----------

@app.get("/api/reports/summary")
def reports_summary(
    period: Annotated[str, Query(pattern="^(daily|weekly|monthly)$")] = "daily",
    start_date: Annotated[Optional[str], Query()] = None,
    end_date: Annotated[Optional[str], Query()] = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = _query_transactions(db, start_date=start_date, end_date=end_date)
    items = [_serialize_transaction(r) for r in rows]
    summary = build_period_summary(items, period=period)
    total = len(items)
    frauds = sum(1 for x in items if x["prediction"] == "FRAUDE")
    return {
        "period": period,
        "total": total,
        "normal": total - frauds,
        "frauds": frauds,
        "fraud_rate": round(frauds / total * 100, 2) if total else 0.0,
        "total_volume": round(sum(x["amount"] for x in items), 2),
        "amount_flagged": round(sum(x["amount"] for x in items if x["prediction"] == "FRAUDE"), 2),
        "series": summary,
    }


@app.get("/api/reports/export")
def export_report(
    format: Annotated[str, Query(pattern="^(pdf|xlsx|csv)$")] = "pdf",
    period: Annotated[str, Query(pattern="^(daily|weekly|monthly)$")] = "daily",
    start_date: Annotated[Optional[str], Query()] = None,
    end_date: Annotated[Optional[str], Query()] = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = _query_transactions(db, start_date=start_date, end_date=end_date)
    items = [_serialize_transaction(r) for r in rows]
    summary = build_period_summary(items, period=period)

    if format == "xlsx":
        content = export_transactions_excel(items, summary_rows=summary)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=fraudshield-rapport-{period}.xlsx"},
        )
    if format == "csv":
        content = export_transactions_csv(items)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename=fraudshield-rapport-{period}.csv"},
        )

    total = len(items)
    frauds = sum(1 for x in items if x["prediction"] == "FRAUDE")
    stats_payload = {
        "total": total,
        "normal": total - frauds,
        "frauds": frauds,
        "fraud_rate": round(frauds / total * 100, 2) if total else 0.0,
        "total_volume": round(sum(x["amount"] for x in items), 2),
        "amount_flagged": round(sum(x["amount"] for x in items if x["prediction"] == "FRAUDE"), 2),
        "model_mode": "machine_learning" if service.model_loaded else "demo_rule",
    }
    alerts = [
        _serialize_alert(a)
        for a in db.query(AlertRecord)
        .options(joinedload(AlertRecord.transaction).joinedload(TransactionRecord.prediction_record))
        .order_by(desc(AlertRecord.id))
        .limit(15)
        .all()
    ]
    period_names = {"daily": "Journalier", "weekly": "Hebdomadaire", "monthly": "Mensuel"}
    pdf_bytes = export_report_pdf(stats_payload, summary, alerts, period_names.get(period, period))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=fraudshield-rapport-{period}.pdf"},
    )


# ---------- Administration (Admin uniquement) ----------

@app.get("/api/admin/users")
def admin_list_users(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.id.asc()).all()
    return [_serialize_user(u) for u in users]


@app.post("/api/admin/users", status_code=201)
def admin_create_user(
    payload: AdminUserCreateIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if payload.role not in VALID_ROLES:
        raise HTTPException(400, "Rôle invalide (admin ou analyst).")
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(400, "Cet email est déjà utilisé.")

    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    log_audit(
        db,
        user=admin,
        action="ADMIN_USER_CREATED",
        resource_type="user",
        resource_id=str(user.id),
        details=f"{user.email} ({user.role})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@app.put("/api/admin/users/{user_id}")
def admin_update_user(
    user_id: int,
    payload: AdminUserUpdateIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "Utilisateur introuvable.")
    if payload.role is not None:
        if payload.role not in VALID_ROLES:
            raise HTTPException(400, "Rôle invalide.")
        if user.id == admin.id and payload.role != "admin":
            raise HTTPException(400, "Impossible de rétrograder votre propre compte administrateur.")
        user.role = payload.role
    if payload.is_active is not None:
        if user.id == admin.id and not payload.is_active:
            raise HTTPException(400, "Impossible de désactiver votre propre compte.")
        user.is_active = payload.is_active
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)

    log_audit(
        db,
        user=admin,
        action="ADMIN_USER_UPDATED",
        resource_type="user",
        resource_id=str(user.id),
        details=f"role={user.role}, active={user.is_active}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@app.delete("/api/admin/users/{user_id}")
def admin_delete_user(
    user_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(400, "Impossible de supprimer votre propre compte.")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "Utilisateur introuvable.")
    email = user.email
    db.delete(user)
    log_audit(
        db,
        user=admin,
        action="ADMIN_USER_DELETED",
        resource_type="user",
        resource_id=str(user_id),
        details=email,
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {"deleted": user_id}


@app.get("/api/admin/audit-logs")
def admin_audit_logs(
    action: Annotated[Optional[str], Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 30,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    total = query.count()
    rows = (
        query.order_by(desc(AuditLog.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [
            {
                "id": log.id,
                "user_email": log.user_email or "Système",
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "details": log.details,
                "ip_address": log.ip_address,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)),
    }


@app.get("/api/admin/models")
def admin_list_models(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.query(ModelVersion).order_by(desc(ModelVersion.id)).all()
    return [_serialize_model_version(m) for m in rows]


@app.put("/api/admin/models/{model_id}/activate")
def admin_activate_model(
    model_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    if not target:
        raise HTTPException(404, "Version du modèle introuvable.")
    db.query(ModelVersion).update({ModelVersion.is_active: False})
    target.is_active = True
    log_audit(
        db,
        user=admin,
        action="MODEL_VERSION_ACTIVATED",
        resource_type="model_version",
        resource_id=str(model_id),
        details=target.version,
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(target)
    return _serialize_model_version(target)


@app.get("/api/admin/settings")
def admin_get_settings(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return {
        "allow_registration": get_setting(db, "allow_registration", "false") == "true",
    }


@app.put("/api/admin/settings")
def admin_update_settings(
    payload: AdminSettingsIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    set_setting(db, "allow_registration", "true" if payload.allow_registration else "false")
    log_audit(
        db,
        user=admin,
        action="SETTINGS_UPDATED",
        resource_type="settings",
        details=f"allow_registration={payload.allow_registration}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {"allow_registration": payload.allow_registration}


@app.delete("/api/transactions")
def admin_clear_transactions(
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    db.query(AlertRecord).delete()
    db.query(PredictionRecord).delete()
    deleted = db.query(TransactionRecord).delete()
    log_audit(
        db,
        user=admin,
        action="TRANSACTIONS_CLEARED",
        resource_type="transaction",
        details=f"{deleted} supprimée(s)",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {"deleted": deleted}
