import React from 'react';
import {
  ShieldCheck,
  ArrowLeftRight,
  AlertTriangle,
  CheckCircle2,
  Activity,
  DollarSign,
  Calendar,
  Bell,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from 'recharts';

export default function Dashboard({
  stats,
  filters,
  onChangeFilters,
  onNavigate,
  onSelectTx,
}) {
  const pieData = [
    { name: 'Normales', value: stats.normal || 0 },
    { name: 'Fraudes', value: stats.frauds || 0 },
  ];

  return (
    <>
      <div className="filtercard">
        <div className="filtertitle">
          <Calendar size={15} />
          <span>Période d’analyse</span>
        </div>
        <div className="periodpills">
          {[
            ['all', 'Tout'],
            ['today', 'Aujourd’hui'],
            ['7d', '7 jours'],
            ['30d', '30 jours'],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`tabpill ${filters.period === key && !filters.start_date && !filters.end_date ? 'active' : ''}`}
              onClick={() => onChangeFilters({ period: key, start_date: '', end_date: '' })}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="dateinputs">
          <input
            type="date"
            aria-label="Date début"
            value={filters.start_date}
            onChange={(e) => onChangeFilters({ ...filters, period: 'all', start_date: e.target.value })}
          />
          <span>→</span>
          <input
            type="date"
            aria-label="Date fin"
            value={filters.end_date}
            onChange={(e) => onChangeFilters({ ...filters, period: 'all', end_date: e.target.value })}
          />
        </div>
      </div>

      <div className="cards six">
        <StatCard icon={ArrowLeftRight} label="Total transactions" value={stats.total} sub="En base de données" />
        <StatCard icon={CheckCircle2} label="Transactions normales" value={stats.normal} sub="Validées" tone="green" />
        <StatCard icon={AlertTriangle} label="Fraudes détectées" value={stats.frauds} sub="Signalées" tone="red" />
        <StatCard icon={Activity} label="Taux de fraude" value={`${stats.fraud_rate || 0}%`} sub="Sur la période" tone="amber" />
        <StatCard
          icon={DollarSign}
          label="Montant total"
          value={`${Number(stats.total_volume || 0).toLocaleString('fr-FR', { minimumFractionDigits: 2 })} $`}
          sub={`Moy. ${Number(stats.avg_amount || 0).toLocaleString('fr-FR', { minimumFractionDigits: 2 })} $`}
        />
        <StatCard
          icon={ShieldCheck}
          label="Montant des fraudes"
          value={`${Number(stats.amount_flagged || 0).toLocaleString('fr-FR', { minimumFractionDigits: 2 })} $`}
          sub={`${stats.pending_alerts || 0} alerte(s) ouverte(s)`}
          tone="red"
          onClick={() => onNavigate('Alertes')}
        />
      </div>

      <div className="threecol">
        <section className="panel">
          <div className="panelhead">
            <div>
              <h3>Évolution des scores</h3>
              <p>Probabilité de fraude (%) récente</p>
            </div>
            <span className="live">● DB LIVE</span>
          </div>
          <div className="chartarea">
            {stats.timeline && stats.timeline.length > 0 ? (
              <ResponsiveContainer width="100%" height={230}>
                <AreaChart data={stats.timeline} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="riskGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3e9cff" stopOpacity={0.45} />
                      <stop offset="95%" stopColor="#3e9cff" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="label" stroke="var(--muted)" fontSize={11} />
                  <YAxis domain={[0, 100]} stroke="var(--muted)" fontSize={11} unit="%" />
                  <Tooltip />
                  <Area type="monotone" dataKey="probability" stroke="#3e9cff" strokeWidth={2} fill="url(#riskGrad)" />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <EmptyChart label="Aucune transaction sur cette période." />
            )}
          </div>
        </section>

        <section className="panel">
          <div className="panelhead">
            <div>
              <h3>Fraudes par période</h3>
              <p>Volume quotidien normal vs fraude</p>
            </div>
          </div>
          <div className="chartarea">
            {stats.frauds_by_period && stats.frauds_by_period.length > 0 ? (
              <ResponsiveContainer width="100%" height={230}>
                <BarChart data={stats.frauds_by_period} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="period_label" stroke="var(--muted)" fontSize={10} />
                  <YAxis stroke="var(--muted)" fontSize={11} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="normal_count" name="Normales" fill="#20c997" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="fraud_count" name="Fraudes" fill="#fb5c69" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <EmptyChart label="Aucune série périodique disponible." />
            )}
          </div>
        </section>

        <section className="panel">
          <div className="panelhead">
            <div>
              <h3>Répartition Normal / Fraude</h3>
              <p>Proportion globale</p>
            </div>
          </div>
          <div className="chartarea">
            {stats.total > 0 ? (
              <ResponsiveContainer width="100%" height={200}>
                <PieChart>
                  <Pie data={pieData} dataKey="value" nameKey="name" innerRadius={55} outerRadius={82} paddingAngle={5}>
                    {pieData.map((_, i) => (
                      <Cell key={i} fill={i ? '#fb5c69' : '#20c997'} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <EmptyChart label="Lancez une prédiction ou un import CSV." />
            )}
          </div>
          <div className="legend">
            <span><i className="green" />Normales ({stats.normal})</span>
            <span><i className="red" />Fraudes ({stats.frauds})</span>
          </div>
        </section>
      </div>

      <div className="twocol">
        <section className="panel">
          <div className="panelhead">
            <div>
              <h3>Dernières transactions</h3>
              <p>Enregistrées en base</p>
            </div>
            <button type="button" className="textbtn" onClick={() => onNavigate('Transactions')}>
              Voir tout →
            </button>
          </div>
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Date</th>
                  <th>Montant</th>
                  <th>Verdict</th>
                  <th>Probabilité</th>
                </tr>
              </thead>
              <tbody>
                {stats.recent_transactions && stats.recent_transactions.length > 0 ? (
                  stats.recent_transactions.map((r) => (
                    <tr key={r.id} className="clickable" onClick={() => onSelectTx(r)}>
                      <td>#{r.id}</td>
                      <td>{r.date ? new Date(r.date).toLocaleString('fr-FR') : '—'}</td>
                      <td>{Number(r.amount).toFixed(2)} $</td>
                      <td>
                        <span className={`pill ${r.prediction === 'FRAUDE' ? 'fraud' : 'normal'}`}>
                          {r.prediction === 'FRAUDE' ? 'Frauduleuse' : 'Normal'}
                        </span>
                      </td>
                      <td>{(r.probability * 100).toFixed(1)}%</td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="5" className="emptycell">Aucune transaction.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section className="panel">
          <div className="panelhead">
            <div>
              <h3>Dernières alertes</h3>
              <p>Incidents à qualifier</p>
            </div>
            <button type="button" className="textbtn" onClick={() => onNavigate('Alertes')}>
              Centre alertes →
            </button>
          </div>
          {stats.recent_alerts && stats.recent_alerts.length > 0 ? (
            <div className="compactalerts">
              {stats.recent_alerts.map((a) => (
                <div key={a.id} className="compactalert">
                  <div className="alertsymbol">
                    <Bell size={16} />
                  </div>
                  <div className="compactbody">
                    <b>Alerte #{a.id} · Tx #{a.transaction_id}</b>
                    <span>{a.risk_level} ({(a.fraud_probability * 100).toFixed(1)}%) · {a.status}</span>
                  </div>
                  <span className={`pill ${a.status === 'Résolue' ? 'normal' : a.status === 'En cours' ? 'warn' : 'fraud'}`}>
                    {a.status}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <EmptyChart label="Aucune alerte générée." />
          )}
        </section>
      </div>
    </>
  );
}

function StatCard({ icon: Icon, label, value, sub, tone = 'blue', onClick }) {
  return (
    <div className={`stat ${onClick ? 'clickable' : ''}`} onClick={onClick}>
      <div className={`staticon ${tone}`}>
        <Icon size={19} />
      </div>
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{sub}</small>
    </div>
  );
}

function EmptyChart({ label }) {
  return (
    <div className="emptychart">
      <Activity size={26} />
      <span>{label}</span>
    </div>
  );
}
