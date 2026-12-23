import React, { useMemo, useState } from 'react';
import { AlertTriangle, Bell, Save } from 'lucide-react';
import { updateAlert } from '../api';

const STATUS_FILTERS = ['Toutes', 'Nouvelle', 'En cours', 'Résolue'];
const ALERT_STATUSES = ['Nouvelle', 'En cours', 'Résolue'];

export default function AlertsPanel({ alerts, onUpdated, onNotify }) {
  const [filter, setFilter] = useState('Toutes');
  const [notes, setNotes] = useState({});
  const [savingId, setSavingId] = useState(null);

  const counts = useMemo(() => {
    const map = { Toutes: alerts.length };
    ALERT_STATUSES.forEach((s) => {
      map[s] = alerts.filter((a) => a.status === s).length;
    });
    return map;
  }, [alerts]);

  const visibleAlerts = useMemo(() => {
    if (filter === 'Toutes') return alerts;
    return alerts.filter((a) => a.status === filter);
  }, [alerts, filter]);

  async function handleStatusChange(alert, newStatus) {
    setSavingId(alert.id);
    try {
      await updateAlert(alert.id, { status: newStatus });
      await onUpdated();
      onNotify('success', `Alerte #${alert.id} mise à jour : « ${newStatus} ».`);
    } catch {
      onNotify('error', 'Impossible de modifier le statut de l’alerte.');
    } finally {
      setSavingId(null);
    }
  }

  async function handleSaveNote(alert) {
    setSavingId(alert.id);
    try {
      const noteValue = notes[alert.id] ?? alert.analyst_note ?? '';
      await updateAlert(alert.id, { analyst_note: noteValue });
      await onUpdated();
      onNotify('success', `Note enregistrée pour l’alerte #${alert.id}.`);
    } catch {
      onNotify('error', 'Impossible d’enregistrer la note.');
    } finally {
      setSavingId(null);
    }
  }

  return (
    <section className="panel">
      <div className="panelhead">
        <div>
          <h3>Gestion des alertes</h3>
          <p>Suivi et résolution des transactions suspectes détectées</p>
        </div>
        <span className="tag">{alerts.length} ALERTE(S)</span>
      </div>

      <div className="tabbar">
        {STATUS_FILTERS.map((s) => (
          <button
            key={s}
            type="button"
            className={`tabpill ${filter === s ? 'active' : ''}`}
            onClick={() => setFilter(s)}
          >
            {s} <span>{counts[s] ?? 0}</span>
          </button>
        ))}
      </div>

      {visibleAlerts.length > 0 ? (
        <div className="alertlist">
          {visibleAlerts.map((a) => {
            const currentNote = notes[a.id] ?? a.analyst_note ?? '';
            return (
              <div className="alertcard" key={a.id}>
                <div className="alertmain">
                  <div className="alertsymbol">
                    <AlertTriangle size={20} />
                  </div>
                  <div className="alerttext">
                    <div className="alertheader">
                      <b>Alerte #{a.id} · Transaction #{a.transaction_id}</b>
                      <span className={`pill ${a.risk_level === 'Élevé' ? 'fraud' : 'warn'}`}>
                        Gravité {a.risk_level}
                      </span>
                      <span className="amountpill">
                        {(a.fraud_probability * 100).toFixed(1)}% ·{' '}
                        {a.amount != null ? `${Number(a.amount).toFixed(2)} $` : '—'}
                      </span>
                    </div>
                    <span className="alertdesc">{a.description}</span>
                    <small>
                      Détectée le {a.date ? new Date(a.date).toLocaleString('fr-FR') : '—'}
                      {a.updated_at ? ` · Dernière action ${new Date(a.updated_at).toLocaleString('fr-FR')}` : ''}
                    </small>
                  </div>
                  <select
                    value={a.status}
                    disabled={savingId === a.id}
                    onChange={(e) => handleStatusChange(a, e.target.value)}
                    aria-label={`Statut alerte ${a.id}`}
                  >
                    {ALERT_STATUSES.map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                </div>

                <div className="alertnote">
                  <input
                    type="text"
                    placeholder="Note d'investigation de l'analyste…"
                    value={currentNote}
                    onChange={(e) => setNotes((prev) => ({ ...prev, [a.id]: e.target.value }))}
                  />
                  <button
                    type="button"
                    className="secondary smallbtn"
                    disabled={savingId === a.id}
                    onClick={() => handleSaveNote(a)}
                  >
                    <Save size={13} /> Enregistrer
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="empty">
          <Bell size={28} />
          <b>Aucune alerte dans cette catégorie</b>
          <span>Les prédictions Frauduleuses créent automatiquement une alerte « Nouvelle ».</span>
        </div>
      )}
    </section>
  );
}
