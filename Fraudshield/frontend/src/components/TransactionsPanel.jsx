import React, { useCallback, useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, Download, FileSpreadsheet, Search } from 'lucide-react';
import { downloadTransactionsExport, fetchTransactionDetail, fetchTransactions } from '../api';

export default function TransactionsPanel({ refreshKey, onSelectTx, onNotify }) {
  const [search, setSearch] = useState('');
  const [predFilter, setPredFilter] = useState('');
  const [riskFilter, setRiskFilter] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchTransactions({
        search: search.trim(),
        prediction: predFilter,
        risk_level: riskFilter,
        start_date: startDate,
        end_date: endDate,
        page,
        page_size: 15,
      });
      setData(res);
    } catch {
      onNotify('error', 'Impossible de charger les transactions.');
    } finally {
      setLoading(false);
    }
  }, [search, predFilter, riskFilter, startDate, endDate, page, onNotify]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  async function handleInspect(row) {
    try {
      const full = await fetchTransactionDetail(row.id);
      onSelectTx(full);
    } catch {
      onSelectTx(row);
    }
  }

  async function handleExport(format) {
    try {
      await downloadTransactionsExport(format, {
        search: search.trim(),
        prediction: predFilter,
        risk_level: riskFilter,
        start_date: startDate,
        end_date: endDate,
      });
    } catch {
      onNotify('error', `Export ${format.toUpperCase()} impossible.`);
    }
  }

  return (
    <section className="panel">
      <div className="panelhead">
        <div>
          <h3>Gestion des transactions</h3>
          <p>{data.total} transaction(s) enregistrée(s) · Cliquez sur une ligne pour inspecter</p>
        </div>
        <div className="btnrow">
          <button type="button" className="secondary smallbtn" onClick={() => handleExport('csv')}>
            <Download size={14} /> Export CSV
          </button>
          <button type="button" className="secondary smallbtn" onClick={() => handleExport('xlsx')}>
            <FileSpreadsheet size={14} /> Export Excel
          </button>
        </div>
      </div>

      <div className="filterbar">
        <div className="searchwrap">
          <Search size={15} />
          <input
            type="text"
            placeholder="Rechercher par ID, marchand, canal, pays…"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
          />
        </div>
        <select
          value={predFilter}
          onChange={(e) => {
            setPage(1);
            setPredFilter(e.target.value);
          }}
        >
          <option value="">Toutes prédictions</option>
          <option value="FRAUDE">Frauduleuses</option>
          <option value="NORMALE">Normales</option>
        </select>
        <select
          value={riskFilter}
          onChange={(e) => {
            setPage(1);
            setRiskFilter(e.target.value);
          }}
        >
          <option value="">Tous risques</option>
          <option value="Élevé">Élevé</option>
          <option value="Moyen">Moyen</option>
          <option value="Faible">Faible</option>
        </select>
        <input
          type="date"
          value={startDate}
          onChange={(e) => {
            setPage(1);
            setStartDate(e.target.value);
          }}
        />
        <input
          type="date"
          value={endDate}
          onChange={(e) => {
            setPage(1);
            setEndDate(e.target.value);
          }}
        />
      </div>

      <div className="tablewrap">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Date</th>
              <th>Montant</th>
              <th>Prédiction</th>
              <th>Probabilité</th>
              <th>Niveau de risque</th>
              <th>Source</th>
              <th>Statut</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan="8" className="emptycell">Chargement…</td>
              </tr>
            ) : data.items.length > 0 ? (
              data.items.map((r) => (
                <tr key={r.id} className="clickable" onClick={() => handleInspect(r)}>
                  <td>#{r.id}</td>
                  <td>{r.date ? new Date(r.date).toLocaleString('fr-FR') : '—'}</td>
                  <td>{Number(r.amount).toLocaleString('fr-FR', { minimumFractionDigits: 2 })} $</td>
                  <td>
                    <span className={`pill ${r.prediction === 'FRAUDE' ? 'fraud' : 'normal'}`}>
                      {r.prediction === 'FRAUDE' ? 'Frauduleuse' : 'Normal'}
                    </span>
                  </td>
                  <td>{(r.probability * 100).toFixed(2)}%</td>
                  <td>{r.risk_level}</td>
                  <td>{r.source}</td>
                  <td>{r.status}</td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan="8" className="emptycell">Aucune transaction trouvée.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="pagination">
        <span>
          Page {data.page} sur {data.total_pages} ({data.total} résultats)
        </span>
        <div className="btnrow">
          <button
            type="button"
            className="secondary smallbtn"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            <ChevronLeft size={14} /> Précédent
          </button>
          <button
            type="button"
            className="secondary smallbtn"
            disabled={page >= data.total_pages}
            onClick={() => setPage((p) => p + 1)}
          >
            Suivant <ChevronRight size={14} />
          </button>
        </div>
      </div>
    </section>
  );
}
