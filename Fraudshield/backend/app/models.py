"""Modèles ORM SQLAlchemy : users, transactions, predictions, alerts, audit_logs, model_versions."""
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from .database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(120), nullable=False)
    email = Column(String(190), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False, default="analyst", index=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    transactions = relationship("TransactionRecord", back_populates="user")
    audit_logs = relationship("AuditLog", back_populates="user")


class AppSetting(Base):
    __tablename__ = "app_settings"

    setting_key = Column(String(80), primary_key=True)
    setting_value = Column(String(255), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    version = Column(String(60), nullable=False, unique=True)
    algorithm = Column(String(120), nullable=False)
    hyperparameters_json = Column(Text, nullable=False, default="{}")
    metrics_json = Column(Text, nullable=False, default="{}")
    eda_json = Column(Text, nullable=False, default="{}")
    dataset_name = Column(String(160), nullable=False, default="creditcard.csv")
    sample_count = Column(Integer, nullable=False, default=0)
    is_active = Column(Boolean, nullable=False, default=False, index=True)
    trained_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    predictions = relationship("PredictionRecord", back_populates="model_version")


class TransactionRecord(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    tx_time = Column(Float, default=0.0, nullable=False)
    amount = Column(Float, nullable=False)
    v_features_json = Column(Text, nullable=True)
    merchant = Column(String(120), nullable=True)
    channel = Column(String(60), default="Carte en ligne", nullable=False)
    country = Column(String(60), default="France", nullable=False)
    source = Column(String(30), nullable=False, default="manual")
    transaction_date = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    user = relationship("User", back_populates="transactions")
    prediction_record = relationship(
        "PredictionRecord",
        back_populates="transaction",
        uselist=False,
        cascade="all, delete-orphan",
    )
    alert = relationship(
        "AlertRecord",
        back_populates="transaction",
        uselist=False,
        cascade="all, delete-orphan",
    )


class PredictionRecord(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    transaction_id = Column(
        Integer,
        ForeignKey("transactions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    model_version_id = Column(
        Integer,
        ForeignKey("model_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    prediction = Column(String(20), nullable=False, index=True)
    probability = Column(Float, nullable=False)
    risk_level = Column(String(20), nullable=False, index=True)
    model_mode = Column(String(40), nullable=False, default="demo_rule")
    reasons_json = Column(Text, nullable=False, default="[]")
    predicted_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    transaction = relationship("TransactionRecord", back_populates="prediction_record")
    model_version = relationship("ModelVersion", back_populates="predictions")


class AlertRecord(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    transaction_id = Column(
        Integer,
        ForeignKey("transactions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    risk_level = Column(String(20), nullable=False)
    fraud_probability = Column(Float, nullable=False, default=0.0)
    description = Column(Text, nullable=False)
    status = Column(String(40), nullable=False, default="Nouvelle", index=True)
    analyst_note = Column(Text, nullable=False, default="")
    assigned_to = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    transaction = relationship("TransactionRecord", back_populates="alert")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    user_email = Column(String(190), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(60), nullable=False)
    resource_id = Column(String(60), nullable=True)
    details = Column(Text, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    user = relationship("User", back_populates="audit_logs")
