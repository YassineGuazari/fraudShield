import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, ClipboardPaste, ShieldAlert } from 'lucide-react';
import { predictTransaction } from '../api';

const V_KEYS = Array.from({ length: 28 }, (_, i) => `V${i + 1}`);

function emptyVMap() {
  return Object.fromEntries(V_KEYS.map((k) => [k, '']));
}

export default function DetectionPanel({ health, onAnalyzed, onNotify, onNavigate }) {
  const [time, setTime] = useState('0');
  const [amount, setAmount] = useState('');
  const [merchant, setMerchant] = useState('');
  const [channel, setChannel] = useState('Carte en ligne');
  const [country, setCountry] = useState('France');
  const [vValues, setVValues] = useState(emptyVMap);
  const [csvRow, setCsvRow] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  const mlActive = Boolean(health?.model_loaded);

  function handleVChange(key, value) {
    setVValues((prev) => ({ ...prev, [key]: value }));
  }

  function handleApplyCsvRow() {
    const parts = csvRow
      .trim()
      .split(/[\s,;]+/)
      .filter(Boolean);
    if (parts.length !== 30 && parts.length !== 31) {
      onNotify(
        'error',
        'Collez exactement 30 valeurs (Time, V1..V28, Amount) ou 31 avec Class en fin de ligne.',
      );
      return;
    }
    const nums = parts.slice(0, 30).map(Number);
    if (nums.some((n) => !Number.isFinite(n))) {
      onNotify('error', 'La ligne collée contient des valeurs non numériques.');
      return;
    }
    setTime(String(nums[0]));
    const nextV = {};
    V_KEYS.forEach((k, idx) => {
      nextV[k] = String(nums[idx + 1]);
    });
    setVValues(nextV);
    setAmount(String(nums[29]));
    onNotify('info', 'Les 30 variables ont été remplies depuis la ligne collée.');
  }

  function handleResetForm() {
    setTime('0');
    setAmount('');
    setMerchant('');
    setVValues(emptyVMap());
    setCsvRow('');
    setResult(null);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    const numTime = Number(time);
    const numAmount = Number(amount);

    if (time === '' || !Number.isFinite(numTime) || numTime < 0) {
      onNotify('error', 'La variable Time doit être un nombre positif ou nul.');
      return;
    }
    if (amount === '' || !Number.isFinite(numAmount) || numAmount < 0) {
      onNotify('error', 'La variable Amount doit être un nombre positif valide.');
      return;
    }

    const filledCount = V_KEYS.filter((k) => vValues[k].trim() !== '').length;
    if (mlActive && filledCount !== 28) {
      onNotify(
        'error',
        'Le modèle Random Forest est actif : les 28 variables V1 à V28 sont obligatoires.',
      );
      return;
    }
    if (!mlActive && filledCount > 0 && filledCount < 28) {
      onNotify('error', 'Veuillez remplir les 28 variables V1 à V28 ou toutes les laisser vides.');
      return;
    }

    let features = null;
    if (filledCount === 28) {
      features = V_KEYS.map((k) => Number(vValues[k]));
      if (features.some((v) => !Number.isFinite(v))) {
        onNotify('error', 'Toutes les variables V1 à V28 doivent être des nombres valides.');
        return;
      }
    }

    setBusy(true);
    setResult(null);
    try {
      const data = await predictTransaction({
        time: numTime,
        amount: numAmount,
        features,
        merchant: merchant.trim() || null,
        channel,
        country,
      });
      setResult(data);
      await onAnalyzed();
      onNotify(
        data.prediction === 'FRAUDE' ? 'warning' : 'success',
        `Transaction #${data.id} enregistrée : ${data.prediction === 'FRAUDE' ? 'Frauduleuse' : 'Normal'} (${(data.probability * 100).toFixed(1)}%).`,
      );
    } catch (err) {
      onNotify('error', err.response?.data?.detail || 'Erreur lors de la prédiction.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel">
      <div className="panelhead">
        <div>
          <h3>Détection intelligente (30 variables)</h3>
          <p>
            Saisissez les 30 caractéristiques du dataset Credit Card Fraud (Time, V1–V28, Amount).
          </p>
        </div>
        <span className={`tag ${mlActive ? '' : 'warn'}`}>
          {mlActive ? 'MODÈLE RANDOM FOREST ACTIF' : 'MODE DÉMO (MODÈLE NON ENTRAÎNÉ)'}
        </span>
      </div>

      {!mlActive && (
        <div className="notice warning">
          <span>
            Aucun modèle <code>fraud_model.joblib</code> n’est encore chargé. Placez{' '}
            <code>creditcard.csv</code> dans <code>machine_learning/dataset/</code> et exécutez{' '}
            <code>python train.py</code> pour activer le modèle Random Forest réel.
          </span>
        </div>
      )}

      <div className="pasterow">
        <input
          type="text"
          placeholder="Coller une ligne CSV complète (Time, V1…V28, Amount)"
          value={csvRow}
          onChange={(e) => setCsvRow(e.target.value)}
        />
        <button type="button" className="secondary smallbtn" onClick={handleApplyCsvRow}>
          <ClipboardPaste size={14} /> Remplir les 30 champs
        </button>
        <button type="button" className="secondary smallbtn" onClick={handleResetForm}>
          Effacer
        </button>
      </div>

      <form onSubmit={handleSubmit} className="detectform">
        <div className="formgrid three">
          <div>
            <label htmlFor="tx-time">Time (secondes) *</label>
            <input
              id="tx-time"
              type="number"
              min="0"
              step="any"
              required
              value={time}
              onChange={(e) => setTime(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="tx-amount">Amount ($) *</label>
            <input
              id="tx-amount"
              type="number"
              min="0"
              step="0.01"
              required
              placeholder="Ex. 149.90"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="tx-merchant">Libellé / Marchand (optionnel)</label>
            <input
              id="tx-merchant"
              type="text"
              placeholder="Ex. Terminal CB #42"
              value={merchant}
              onChange={(e) => setMerchant(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="tx-channel">Canal</label>
            <select id="tx-channel" value={channel} onChange={(e) => setChannel(e.target.value)}>
              <option>Carte en ligne</option>
              <option>TPE / Magasin</option>
              <option>Paiement mobile</option>
              <option>Virement</option>
              <option>Crypto / International</option>
            </select>
          </div>
          <div>
            <label htmlFor="tx-country">Zone géographique</label>
            <select id="tx-country" value={country} onChange={(e) => setCountry(e.target.value)}>
              <option>France</option>
              <option>Europe (SEPA)</option>
              <option>Amérique du Nord</option>
              <option>Hors zone / À risque</option>
            </select>
          </div>
        </div>

        <div className="vgridtitle">
          Variables anonymisées PCA : V1 à V28 {mlActive ? '(obligatoires)' : '(optionnelles en mode démo)'}
        </div>
        <div className="vgrid">
          {V_KEYS.map((key) => (
            <div key={key} className="vfield">
              <label htmlFor={`feat-${key}`}>{key}</label>
              <input
                id={`feat-${key}`}
                type="number"
                step="any"
                required={mlActive}
                placeholder="0.00"
                value={vValues[key]}
                onChange={(e) => handleVChange(key, e.target.value)}
              />
            </div>
          ))}
        </div>

        <button type="submit" className="primary" disabled={busy}>
          {busy ? 'Prédiction en cours…' : 'Analyser et enregistrer'}
        </button>
      </form>

      {result && (
        <div className={`result ${result.prediction === 'FRAUDE' ? 'danger' : 'success'}`}>
          <div className="resulticon">
            {result.prediction === 'FRAUDE' ? <AlertTriangle size={26} /> : <CheckCircle2 size={26} />}
          </div>
          <div className="resultbody">
            <span>
              PRÉDICTION #{result.id} · {result.date ? new Date(result.date).toLocaleString('fr-FR') : ''}
            </span>
            <div className="resulttop">
              <h2>{result.prediction === 'FRAUDE' ? 'Frauduleuse' : 'Normal'}</h2>
              <span className={`pill ${result.prediction === 'FRAUDE' ? 'fraud' : 'normal'}`}>
                Risque {result.risk_level}
              </span>
            </div>

            <div className="probblock">
              <div className="probhead">
                <span>Probabilité de fraude</span>
                <b>{(result.probability * 100).toFixed(2)}%</b>
              </div>
              <div className="probtrack">
                <div
                  className={`probfill ${result.prediction === 'FRAUDE' ? 'fraud' : result.probability >= 0.35 ? 'warn' : 'normal'}`}
                  style={{ width: `${Math.min(100, Math.max(2, result.probability * 100))}%` }}
                />
              </div>
            </div>

            {result.reasons && result.reasons.length > 0 && (
              <div className="reasonsblock">
                <span className="reasonslabel">
                  <ShieldAlert size={13} /> Explication du résultat
                </span>
                <div className="reasonchips">
                  {result.reasons.map((r, i) => (
                    <span key={i} className="reasonchip">{r}</span>
                  ))}
                </div>
              </div>
            )}

            <div className="resultfooter">
              <small>
                Moteur : {result.model_mode === 'machine_learning' ? 'Random Forest entraîné' : 'Règle de démonstration'} · Enregistrée en base
              </small>
              {result.alert_id && (
                <button type="button" className="textbtn" onClick={() => onNavigate('Alertes')}>
                  Voir l’alerte #{result.alert_id} →
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
