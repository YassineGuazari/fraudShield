import React, { useState } from 'react';
import { Download, FileSpreadsheet, Upload } from 'lucide-react';
import { downloadTransactionsExport, uploadCsv } from '../api';

export default function ImportPanel({ health, onUploaded, onNotify }) {
  const [file, setFile] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [summary, setSummary] = useState(null);

  const mlActive = Boolean(health?.model_loaded);

  function handleDrop(e) {
    e.preventDefault();
    setDragging(false);
    const dropped = e.dataTransfer?.files?.[0];
    if (dropped) {
      setFile(dropped);
    }
  }

  async function handleUpload() {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.csv')) {
      onNotify('error', 'Veuillez sélectionner un fichier avec l’extension .csv.');
      return;
    }
    setBusy(true);
    setSummary(null);
    try {
      const res = await uploadCsv(file);
      setSummary(res);
      await onUploaded();
      onNotify(
        res.frauds > 0 ? 'warning' : 'success',
        `Import terminé : ${res.count} ligne(s), ${res.frauds} fraude(s) enregistrée(s) en base.`,
      );
    } catch (err) {
      onNotify('error', err.response?.data?.detail || 'Fichier CSV invalide ou colonnes manquantes.');
    } finally {
      setBusy(false);
    }
  }

  async function handleExport(format) {
    try {
      await downloadTransactionsExport(format, {});
    } catch {
      onNotify('error', 'Export impossible.');
    }
  }

  return (
    <section className="panel">
      <div className="panelhead">
        <div>
          <h3>Importation CSV par lot</h3>
          <p>
            Format attendu : <code>Time</code>, <code>V1</code>…<code>V28</code>, <code>Amount</code>
            {mlActive ? ' (toutes obligatoires pour le modèle ML)' : ' (Time et Amount obligatoires en mode démo)'}.
          </p>
        </div>
        <div className="btnrow">
          <button type="button" className="secondary smallbtn" onClick={() => handleExport('csv')}>
            <Download size={14} /> Exporter CSV
          </button>
          <button type="button" className="secondary smallbtn" onClick={() => handleExport('xlsx')}>
            <FileSpreadsheet size={14} /> Exporter Excel
          </button>
        </div>
      </div>

      <div
        className={`dropzone ${dragging ? 'dragging' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
      >
        <Upload size={32} />
        <b>Glissez-déposez votre fichier CSV ou parcourez</b>
        <span>
          Validation stricte des colonnes et types numériques. Jusqu’à 5 000 transactions par import.
        </span>
        <input
          type="file"
          accept=".csv"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
        />
        {file && (
          <strong className="selectedfile">
            <FileSpreadsheet size={15} /> {file.name} ({Math.max(1, Math.round(file.size / 1024))} Ko)
          </strong>
        )}
      </div>

      <button type="button" className="primary" disabled={!file || busy} onClick={handleUpload}>
        {busy ? 'Analyse et enregistrement en cours…' : 'Analyser et enregistrer en base'}
      </button>

      {summary && (
        <div className="importsummary">
          <div className="summarykpis four">
            <div>
              <span>Total analysé</span>
              <strong>{summary.count}</strong>
            </div>
            <div>
              <span>Frauduleuses</span>
              <strong className="textred">{summary.frauds}</strong>
            </div>
            <div>
              <span>Normales</span>
              <strong className="textgreen">{summary.normal}</strong>
            </div>
            <div>
              <span>Taux / Volume</span>
              <strong>{summary.fraud_rate}% · {Number(summary.total_amount).toFixed(0)} $</strong>
            </div>
          </div>

          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Time</th>
                  <th>Montant</th>
                  <th>Prédiction</th>
                  <th>Probabilité</th>
                  <th>Risque</th>
                </tr>
              </thead>
              <tbody>
                {summary.results.slice(0, 30).map((r) => (
                  <tr key={r.id}>
                    <td>#{r.id}</td>
                    <td>{r.time} s</td>
                    <td>{Number(r.amount).toFixed(2)} $</td>
                    <td>
                      <span className={`pill ${r.prediction === 'FRAUDE' ? 'fraud' : 'normal'}`}>
                        {r.prediction === 'FRAUDE' ? 'Frauduleuse' : 'Normal'}
                      </span>
                    </td>
                    <td>{(r.probability * 100).toFixed(2)}%</td>
                    <td>{r.risk_level}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
