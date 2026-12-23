import React from 'react';
import { AlertTriangle, CheckCircle2, ShieldAlert, X } from 'lucide-react';

export default function TransactionModal({ tx, onClose, onGoToAlerts }) {
  if (!tx) return null;

  const isFraud = tx.prediction === 'FRAUDE';
  const pct = (tx.probability * 100).toFixed(2);

  return (
    <div className="modaloverlay" onClick={onClose} role="dialog" aria-modal="true">
      <div className="modalcard wide" onClick={(e) => e.stopPropagation()}>
        <div className="modalhead">
          <div className="modaltitle">
            <span className={`pill ${isFraud ? 'fraud' : 'normal'}`}>
              {isFraud ? <AlertTriangle size={12} /> : <CheckCircle2 size={12} />}
              {isFraud ? 'Frauduleuse' : 'Normal'}
            </span>
            <h3>Transaction #{tx.id}</h3>
          </div>
          <button type="button" className="iconbtn" onClick={onClose} aria-label="Fermer">
            <X size={18} />
          </button>
        </div>

        <div className="modalgrid">
          <div className="detailitem">
            <span>Montant</span>
            <strong>{Number(tx.amount).toLocaleString('fr-FR', { minimumFractionDigits: 2 })} $</strong>
          </div>
          <div className="detailitem">
            <span>Time (dataset)</span>
            <strong>{tx.time} s</strong>
          </div>
          <div className="detailitem">
            <span>Date d’enregistrement</span>
            <strong>{tx.date ? new Date(tx.date).toLocaleString('fr-FR') : '—'}</strong>
          </div>
          <div className="detailitem">
            <span>Contexte</span>
            <strong>{tx.merchant || '—'} · {tx.channel} · {tx.country}</strong>
          </div>
          <div className="detailitem">
            <span>Niveau de risque</span>
            <strong>{tx.risk_level}</strong>
          </div>
          <div className="detailitem">
            <span>Statut</span>
            <strong>{tx.status}</strong>
          </div>
        </div>

        <div className="probblock">
          <div className="probhead">
            <span>Probabilité estimée</span>
            <b>{pct}%</b>
          </div>
          <div className="probtrack">
            <div
              className={`probfill ${isFraud ? 'fraud' : tx.probability >= 0.35 ? 'warn' : 'normal'}`}
              style={{ width: `${Math.min(100, Math.max(2, tx.probability * 100))}%` }}
            />
          </div>
        </div>

        <div className="reasonsblock">
          <span className="reasonslabel">
            <ShieldAlert size={14} /> Explication ({tx.model_mode === 'machine_learning' ? 'Random Forest ML' : 'Mode Démo'})
          </span>
          <div className="reasonchips">
            {(tx.reasons && tx.reasons.length ? tx.reasons : ['Aucun facteur spécifique']).map((r, i) => (
              <span key={i} className="reasonchip">{r}</span>
            ))}
          </div>
        </div>

        {Array.isArray(tx.features) && tx.features.length === 28 && (
          <div className="featurespreview">
            <span>Variables V1–V28 enregistrées</span>
            <div className="vchips">
              {tx.features.map((val, idx) => (
                <span key={idx}>V{idx + 1}: {Number(val).toFixed(3)}</span>
              ))}
            </div>
          </div>
        )}

        <div className="modalactions">
          {tx.alert_id && (
            <button
              type="button"
              className="secondary"
              onClick={() => {
                onClose();
                onGoToAlerts();
              }}
            >
              Ouvrir dans Alertes
            </button>
          )}
          <button type="button" className="primary" onClick={onClose}>
            Fermer
          </button>
        </div>
      </div>
    </div>
  );
}
