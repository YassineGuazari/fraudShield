import React, { useCallback, useEffect, useState } from 'react';
import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { downloadReportExport, fetchReportsSummary } from '../api';

export default function ReportsPanel({ onNotify }) {
  const [period, setPeriod] = useState('daily');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchReportsSummary({
        period,
        start_date: startDate,
        end_date: endDate,
      });
      setReport(res);
    } catch {
      onNotify('error', 'Impossible de charger les rapports.');
    } finally {
      setLoading(false);
    }
  }, [period, startDate, endDate, onNotify]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleExport(format) {
    try {
      await downloadReportExport(format, {
        period,
        start_date: startDate,
        end_date: endDate,
      });
      onNotify('success', `Rapport ${format.toUpperCase()} téléchargé.`);
    } catch {
      onNotify('error', `Impossible d'exporter le rapport ${format.toUpperCase()}.`);
    }
  }

  return (
    <section className="panel">
      <div className="panelhead">
        <div>
          <h3>Rapports et analyses</h3>
          <p>Synthèse journalière, hebdomadaire et mensuelle basée sur MySQL</p>
        </div>
        <div className="btnrow">
          <button type="button" className="primary smallbtn" onClick={() => handleExport('pdf')}>
            <FileText size={14} /> Export PDF
          </button>
          <button type="button" className="secondary smallbtn" onClick={() => handleExport('xlsx')}>
            <FileSpreadsheet size={14} /> Export Excel
          </button>
          <button type="button" className="secondary smallbtn" onClick={() => handleExport('csv')}>
            <Download size={14} /> Export CSV
          </button>
        </div>
      </div>

      <div className="filterbar">
        <div className="tabbar inline">
          {[
            ['daily', 'Journalier'],
            ['weekly', 'Hebdomadaire'],
            ['monthly', 'Mensuel'],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`tabpill ${period === key ? 'active' : ''}`}
              onClick={() => setPeriod(key)}
            >
              {label}
            </button>
          ))}
        </div>
        <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
      </div>

      {loading || !report ? (
        <p>Chargement du rapport…</p>
      ) : (
        <>
          <div className="cards four">
            <div className="stat">
              <span>Transactions</span>
              <strong>{report.total}</strong>
              <small>{report.normal} normales · {report.frauds} fraudes</small>
            </div>
            <div className="stat">
              <span>Taux de fraude</span>
              <strong>{report.fraud_rate}%</strong>
            </div>
            <div className="stat">
              <span>Volume total</span>
              <strong>{Number(report.total_volume).toLocaleString('fr-FR', { minimumFractionDigits: 2 })} $</strong>
            </div>
            <div className="stat">
              <span>Montant frauduleux</span>
              <strong className="textred">{Number(report.amount_flagged).toLocaleString('fr-FR', { minimumFractionDigits: 2 })} $</strong>
            </div>
          </div>

          <div className="chartarea tall">
            {report.series && report.series.length > 0 ? (
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={report.series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="period_label" stroke="var(--muted)" fontSize={11} />
                  <YAxis stroke="var(--muted)" fontSize={11} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="normal_count" name="Normales" fill="#20c997" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="fraud_count" name="Fraudes" fill="#fb5c69" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="emptychart">
                <span>Aucune donnée pour cette période.</span>
              </div>
            )}
          </div>

          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Période</th>
                  <th>Total</th>
                  <th>Normales</th>
                  <th>Fraudes</th>
                  <th>Taux de fraude</th>
                  <th>Volume total</th>
                  <th>Montant fraudes</th>
                </tr>
              </thead>
              <tbody>
                {report.series.length > 0 ? (
                  report.series.map((row) => (
                    <tr key={row.period_label}>
                      <td>{row.period_label}</td>
                      <td>{row.total_transactions}</td>
                      <td>{row.normal_count}</td>
                      <td className="textred">{row.fraud_count}</td>
                      <td>{row.fraud_rate}%</td>
                      <td>{Number(row.total_amount).toFixed(2)} $</td>
                      <td>{Number(row.fraud_amount).toFixed(2)} $</td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="7" className="emptycell">Aucune donnée enregistrée.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

