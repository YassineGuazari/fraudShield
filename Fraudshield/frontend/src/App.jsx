import React, { useCallback, useEffect, useState } from 'react';
import { Bell, LogOut, Menu, Moon, Sun } from 'lucide-react';
import {
  fetchAlerts,
  fetchAuthConfig,
  fetchHealth,
  fetchMe,
  fetchStats,
  getStoredToken,
  logoutUser,
  setStoredToken,
  setUnauthorizedHandler,
} from './api';
import LoginView from './components/LoginView';
import Sidebar from './components/Sidebar';
import Dashboard from './components/Dashboard';
import DetectionPanel from './components/DetectionPanel';
import TransactionsPanel from './components/TransactionsPanel';
import AlertsPanel from './components/AlertsPanel';
import ImportPanel from './components/ImportPanel';
import MlEvaluationPanel from './components/MlEvaluationPanel';
import ReportsPanel from './components/ReportsPanel';
import AdminPanel from './components/AdminPanel';
import TransactionModal from './components/TransactionModal';

const EMPTY_STATS = {
  total: 0,
  normal: 0,
  frauds: 0,
  fraud_rate: 0,
  total_volume: 0,
  amount_flagged: 0,
  avg_amount: 0,
  pending_alerts: 0,
  timeline: [],
  frauds_by_period: [],
  recent_transactions: [],
  recent_alerts: [],
};

export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('fraudshield_theme') || 'dark');
  const [user, setUser] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  const [allowRegistration, setAllowRegistration] = useState(false);

  const [page, setPage] = useState('Dashboard');
  const [dashFilters, setDashFilters] = useState({ period: 'all', start_date: '', end_date: '' });
  const [stats, setStats] = useState(EMPTY_STATS);
  const [alerts, setAlerts] = useState([]);
  const [health, setHealth] = useState(null);
  const [apiOnline, setApiOnline] = useState(true);
  const [notice, setNotice] = useState(null);
  const [selectedTx, setSelectedTx] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('fraudshield_theme', theme);
  }, [theme]);

  const notify = useCallback((type, text) => {
    setNotice({ type, text });
  }, []);

  useEffect(() => {
    if (!notice || notice.type === 'error') return undefined;
    const t = setTimeout(() => setNotice(null), 5000);
    return () => clearTimeout(t);
  }, [notice]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setStoredToken('');
      setUser(null);
      setPage('Dashboard');
    });
  }, []);

  useEffect(() => {
    async function bootstrapAuth() {
      try {
        const cfg = await fetchAuthConfig();
        setAllowRegistration(Boolean(cfg.allow_registration));
      } catch {
        setApiOnline(false);
      }

      if (getStoredToken()) {
        try {
          const me = await fetchMe();
          setUser(me);
        } catch {
          setStoredToken('');
        }
      }
      setAuthReady(true);
    }
    bootstrapAuth();
  }, []);

  const refreshAll = useCallback(async () => {
    if (!user) return;
    try {
      const [h, s, a] = await Promise.all([
        fetchHealth(),
        fetchStats(dashFilters),
        fetchAlerts(),
      ]);
      setHealth(h);
      setStats(s);
      setAlerts(a);
      setAllowRegistration(Boolean(h.allow_registration));
      setApiOnline(true);
      setRefreshKey((k) => k + 1);
    } catch {
      setApiOnline(false);
      notify('error', 'API indisponible — vérifiez le serveur FastAPI.');
    }
  }, [user, dashFilters, notify]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  function handleAuthenticated(token, authenticatedUser) {
    setStoredToken(token);
    setUser(authenticatedUser);
    setPage('Dashboard');
    notify('success', `Bienvenue, ${authenticatedUser.name}.`);
  }

  async function handleLogout() {
    try {
      await logoutUser();
    } catch {
      // Ignore si token déjà expiré
    }
    setStoredToken('');
    setUser(null);
    setPage('Dashboard');
  }

  function toggleTheme() {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }

  if (!authReady) {
    return (
      <div className="authpage">
        <div className="authcard">
          <p>Chargement de FraudShield…</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <LoginView
        allowRegistration={allowRegistration}
        theme={theme}
        onToggleTheme={toggleTheme}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  return (
    <div className="app">
      <Sidebar
        page={page}
        onNavigate={setPage}
        pendingAlerts={stats.pending_alerts || 0}
        health={health}
        apiOnline={apiOnline}
        userRole={user.role}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <main className="main">
        <header className="topbar">
          <div className="headerleft">
            <button
              type="button"
              className="mobilemenu"
              onClick={() => setMobileOpen(true)}
              aria-label="Ouvrir le menu"
            >
              <Menu size={20} />
            </button>
            <div>
              <span className="eyebrow">CENTRE DE CONTRÔLE / {page.toUpperCase()}</span>
              <h1>{page === 'Dashboard' ? 'Vue d’ensemble' : page}</h1>
            </div>
          </div>

          <div className="topbarright">
            <button
              type="button"
              className="iconbtn"
              onClick={() => setPage('Alertes')}
              aria-label="Alertes"
              title="Voir les alertes"
            >
              <Bell size={17} />
              {(stats.pending_alerts || 0) > 0 && (
                <span className="dotbadge">{stats.pending_alerts}</span>
              )}
            </button>

            <button
              type="button"
              className="iconbtn"
              onClick={toggleTheme}
              aria-label="Changer de thème"
              title={theme === 'dark' ? 'Passer en mode clair' : 'Passer en mode sombre'}
            >
              {theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
            </button>

            <div className="profile">
              <div className="avatar">{user.name?.charAt(0)?.toUpperCase() || 'U'}</div>
              <div>
                <b>{user.name}</b>
                <small>{user.role === 'admin' ? 'Administrateur' : 'Analyste'}</small>
              </div>
            </div>

            <button
              type="button"
              className="secondary smallbtn"
              onClick={handleLogout}
              title="Déconnexion"
            >
              <LogOut size={14} /> Déconnexion
            </button>
          </div>
        </header>

        {notice && (
          <div className={`notice ${notice.type}`}>
            <span>{notice.text}</span>
            <button type="button" onClick={() => setNotice(null)} aria-label="Fermer">
              ×
            </button>
          </div>
        )}

        {page === 'Dashboard' && (
          <Dashboard
            stats={stats}
            filters={dashFilters}
            onChangeFilters={setDashFilters}
            onNavigate={setPage}
            onSelectTx={setSelectedTx}
          />
        )}

        {page === 'Détection' && (
          <DetectionPanel
            health={health}
            onAnalyzed={refreshAll}
            onNotify={notify}
            onNavigate={setPage}
          />
        )}

        {page === 'Transactions' && (
          <TransactionsPanel
            refreshKey={refreshKey}
            onSelectTx={setSelectedTx}
            onNotify={notify}
          />
        )}

        {page === 'Alertes' && (
          <AlertsPanel alerts={alerts} onUpdated={refreshAll} onNotify={notify} />
        )}

        {page === 'Import CSV' && (
          <ImportPanel health={health} onUploaded={refreshAll} onNotify={notify} />
        )}

        {page === 'Modèle ML' && <MlEvaluationPanel onNotify={notify} />}

        {page === 'Rapports' && <ReportsPanel onNotify={notify} />}

        {page === 'Administration' && user.role === 'admin' && (
          <AdminPanel currentUser={user} onDataChanged={refreshAll} onNotify={notify} />
        )}

        <footer>
          FraudShield © 2026{' '}
          <span>Plateforme d’analyse anti-fraude · JWT + MySQL + Scikit-learn.</span>
        </footer>
      </main>

      <TransactionModal
        tx={selectedTx}
        onClose={() => setSelectedTx(null)}
        onGoToAlerts={() => setPage('Alertes')}
      />
    </div>
  );
}
