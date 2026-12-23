import React from 'react';
import {
  ShieldCheck,
  LayoutDashboard,
  ScanSearch,
  ArrowLeftRight,
  Bell,
  Upload,
  BrainCircuit,
  FileBarChart2,
  ShieldAlert,
  X,
} from 'lucide-react';

const BASE_NAV = [
  { id: 'Dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'Détection', label: 'Détection', icon: ScanSearch },
  { id: 'Transactions', label: 'Transactions', icon: ArrowLeftRight },
  { id: 'Alertes', label: 'Alertes', icon: Bell },
  { id: 'Import CSV', label: 'Import CSV', icon: Upload },
  { id: 'Modèle ML', label: 'Modèle ML', icon: BrainCircuit },
  { id: 'Rapports', label: 'Rapports', icon: FileBarChart2 },
];

export default function Sidebar({
  page,
  onNavigate,
  pendingAlerts,
  health,
  apiOnline,
  userRole,
  mobileOpen,
  onCloseMobile,
}) {
  const items =
    userRole === 'admin'
      ? [...BASE_NAV, { id: 'Administration', label: 'Administration', icon: ShieldAlert }]
      : BASE_NAV;

  return (
    <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
      <div className="brand">
        <div className="brandicon">
          <ShieldCheck size={22} />
        </div>
        <div>
          <b>FraudShield</b>
          <small>INTELLIGENCE PLATFORM</small>
        </div>
        <button
          type="button"
          className="mobileclose"
          onClick={onCloseMobile}
          aria-label="Fermer le menu"
        >
          <X size={18} />
        </button>
      </div>

      <div className="navlabel">NAVIGATION</div>

      <nav className="navlist">
        {items.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`nav ${page === id ? 'active' : ''}`}
            onClick={() => {
              onNavigate(id);
              onCloseMobile();
            }}
          >
            <Icon size={18} />
            <span>{label}</span>
            {id === 'Alertes' && pendingAlerts > 0 && (
              <span className="navbadge">{pendingAlerts}</span>
            )}
          </button>
        ))}
      </nav>

      <div className="sidebottom">
        <div className={`secure ${apiOnline ? '' : 'offline'}`}>
          <span className={`pulse ${apiOnline ? '' : 'offline'}`} />
          {apiOnline ? 'Système opérationnel' : 'API hors ligne'}
        </div>
        <div className="systemmeta">
          <span>
            Moteur :{' '}
            {health?.model_loaded ? 'Random Forest ML' : 'Mode Démo (sans .joblib)'}
          </span>
          <span>Base : {(health?.database || 'mysql').toUpperCase()}</span>
        </div>
        <small>FraudShield v3.0</small>
      </div>
    </aside>
  );
}
