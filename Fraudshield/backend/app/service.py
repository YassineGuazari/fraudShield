"""Service de scoring des transactions (Random Forest ML réel ou mode démo explicable)."""
import math
from pathlib import Path
from typing import Optional
import joblib
import pandas as pd

MODEL_PATH = Path(__file__).with_name("fraud_model.joblib")
FEATURE_COLUMNS = ["Time"] + [f"V{i}" for i in range(1, 29)] + ["Amount"]

CHANNEL_RISK = {
    "TPE / Magasin": 0.0,
    "Paiement mobile": 0.03,
    "Carte en ligne": 0.06,
    "Virement": 0.14,
    "Crypto / International": 0.24,
}

COUNTRY_RISK = {
    "France": 0.0,
    "Europe (SEPA)": 0.04,
    "Amérique du Nord": 0.10,
    "Hors zone / À risque": 0.22,
}


class FraudService:
    """Évalue le risque de fraude d'une transaction sans jamais inventer de vecteurs V1–V28."""

    def __init__(self, model_path: Optional[Path] = None) -> None:
        self.model = None
        self.model_path = model_path or MODEL_PATH
        self.reload_model()

    def reload_model(self) -> bool:
        self.model = None
        if self.model_path.exists():
            try:
                self.model = joblib.load(self.model_path)
            except Exception:
                self.model = None
        return self.model is not None

    @property
    def model_loaded(self) -> bool:
        return self.model is not None

    def _explain_ml_features(self, amount: float, time: float, features: list[float]) -> list[str]:
        reasons: list[str] = []
        top_anomalies = sorted(
            ((idx + 1, abs(val), val) for idx, val in enumerate(features)),
            key=lambda item: item[1],
            reverse=True,
        )
        flagged_dims = [f"V{idx} ({val:+.2f})" for idx, mag, val in top_anomalies[:3] if mag >= 2.0]
        if flagged_dims:
            reasons.append(f"Composantes PCA marquantes : {', '.join(flagged_dims)}")
        if amount >= 2500:
            reasons.append(f"Montant élevé ({amount:,.2f} $)")
        if time > 0:
            hour = (time % 86400) / 3600.0
            if hour < 5.0 or hour >= 23.0:
                reasons.append(f"Horodatage nocturne ({int(hour):02d}h)")
        if not reasons:
            reasons.append("Vecteur V1–V28 conforme à la distribution normale du modèle")
        return reasons

    def _score_demo(
        self,
        amount: float,
        time: float,
        channel: str,
        country: str,
        merchant: Optional[str],
    ) -> tuple[float, list[str]]:
        reasons: list[str] = []
        score = 0.02 + min(0.45, (amount / 10000.0) * 0.42)

        if amount >= 5000:
            score += 0.28
            reasons.append(f"Montant très élevé ({amount:,.2f} $)")
        elif amount >= 2500:
            score += 0.18
            reasons.append("Montant supérieur au seuil de vigilance (2 500 $)")
        elif amount >= 1000:
            score += 0.06
            reasons.append("Montant modérément élevé")

        ch_delta = CHANNEL_RISK.get(channel, 0.05)
        score += ch_delta
        if ch_delta >= 0.12:
            reasons.append(f"Canal sensible ({channel})")

        co_delta = COUNTRY_RISK.get(country, 0.05)
        score += co_delta
        if co_delta >= 0.10:
            reasons.append(f"Zone géographique sensible ({country})")

        if time > 0:
            hour = (time % 86400) / 3600.0
            if hour < 5.0 or hour >= 23.0:
                score += 0.11
                reasons.append(f"Activité nocturne ({int(hour):02d}h)")

        if merchant and any(k in merchant.lower() for k in ("crypto", "exchange", "casino", "wire", "offshore")):
            score += 0.12
            reasons.append(f"Marchand sensible ({merchant})")

        probability = min(0.96, max(0.02, score))
        if not reasons:
            reasons.append("Montant et contexte dans les seuils habituels (mode démo)")
        return probability, reasons

    def predict(
        self,
        amount: float,
        time: float = 0,
        features: Optional[list[float]] = None,
        channel: str = "Carte en ligne",
        country: str = "France",
        merchant: Optional[str] = None,
    ) -> dict:
        if not math.isfinite(amount) or amount < 0:
            raise ValueError("Le montant doit être un nombre positif valide.")
        if not math.isfinite(time) or time < 0:
            raise ValueError("La variable Time doit être un nombre positif ou nul.")

        if features is not None:
            if len(features) != 28 or any(not math.isfinite(float(v)) for v in features):
                raise ValueError("Les variables V1 à V28 doivent contenir exactement 28 nombres valides.")

        if self.model is not None:
            # En mode ML actif, aucune heuristique ne doit remplacer le modèle Random Forest.
            if features is None:
                raise ValueError(
                    "Le modèle Machine Learning est actif et exige les 28 variables V1 à V28."
                )
            row = pd.DataFrame([[float(time), *[float(v) for v in features], float(amount)]], columns=FEATURE_COLUMNS)
            probability = float(self.model.predict_proba(row)[0][1])
            mode = "machine_learning"
            reasons = self._explain_ml_features(float(amount), float(time), [float(v) for v in features])
        else:
            probability, reasons = self._score_demo(float(amount), float(time), channel, country, merchant)
            mode = "demo_rule"

        prediction = "FRAUDE" if probability >= 0.5 else "NORMALE"
        risk = "Élevé" if probability >= 0.75 else "Moyen" if probability >= 0.35 else "Faible"
        return {
            "prediction": prediction,
            "probability": round(probability, 4),
            "risk_level": risk,
            "model_mode": mode,
            "reasons": reasons,
        }
