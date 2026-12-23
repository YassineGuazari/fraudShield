import React, { useCallback, useEffect, useState } from 'react';
import { Trash2, UserPlus } from 'lucide-react';
import {
  activateAdminModel,
  clearTransactions,
  createAdminUser,
  deleteAdminUser,
  fetchAdminModels,
  fetchAdminSettings,
  fetchAdminUsers,
  fetchAuditLogs,
  updateAdminSettings,
  updateAdminUser,
} from '../api';

export default function AdminPanel({ currentUser, onDataChanged, onNotify }) {
  const [tab, setTab] = useState('users');
  const [users, setUsers] = useState([]);
  const [logs, setLogs] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [models, setModels] = useState([]);
  const [allowReg, setAllowReg] = useState(false);

  const [newName, setNewName] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newRole, setNewRole] = useState('analyst');

  const loadAll = useCallback(async () => {
    try {
      const [u, l, m, s] = await Promise.all([
        fetchAdminUsers(),
        fetchAuditLogs({ page: 1, page_size: 40 }),
        fetchAdminModels(),
        fetchAdminSettings(),
      ]);
      setUsers(u);
      setLogs(l);
      setModels(m);
      setAllowReg(Boolean(s.allow_registration));
    } catch {
      onNotify('error', 'Erreur lors du chargement des données d’administration.');
    }
  }, [onNotify]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleCreateUser(e) {
    e.preventDefault();
    try {
      await createAdminUser({
        name: newName,
        email: newEmail,
        password: newPassword,
        role: newRole,
      });
      setNewName('');
      setNewEmail('');
      setNewPassword('');
      setNewRole('analyst');
      await loadAll();
      onNotify('success', 'Nouvel utilisateur créé.');
    } catch (err) {
      onNotify('error', err.response?.data?.detail || 'Création impossible.');
    }
  }

  async function handleToggleActive(user) {
    try {
      await updateAdminUser(user.id, { is_active: !user.is_active });
      await loadAll();
      onNotify('success', `Compte ${user.email} mis à jour.`);
    } catch (err) {
      onNotify('error', err.response?.data?.detail || 'Modification impossible.');
    }
  }

  async function handleRoleChange(user, role) {
    try {
      await updateAdminUser(user.id, { role });
      await loadAll();
      onNotify('success', `Rôle de ${user.email} changé en ${role}.`);
    } catch (err) {
      onNotify('error', err.response?.data?.detail || 'Modification impossible.');
    }
  }

  async function handleDeleteUser(user) {
    try {
      await deleteAdminUser(user.id);
      await loadAll();
      onNotify('info', `Utilisateur ${user.email} supprimé.`);
    } catch (err) {
      onNotify('error', err.response?.data?.detail || 'Suppression impossible.');
    }
  }

  async function handleToggleRegistration() {
    try {
      const res = await updateAdminSettings({ allow_registration: !allowReg });
      setAllowReg(res.allow_registration);
      await loadAll();
      onNotify(
        'info',
        res.allow_registration
          ? 'Inscription publique activée.'
          : 'Inscription publique désactivée.',
      );
    } catch {
      onNotify('error', 'Impossible de modifier le paramètre.');
    }
  }

  async function handleActivateModel(id) {
    try {
      await activateAdminModel(id);
      await loadAll();
      await onDataChanged();
      onNotify('success', 'Version du modèle activée.');
    } catch {
      onNotify('error', 'Impossible d’activer cette version.');
    }
  }

  async function handlePurgeTransactions() {
    if (!window.confirm('Supprimer toutes les transactions et alertes de la base ?')) return;
    try {
      const res = await clearTransactions();
      await loadAll();
      await onDataChanged();
      onNotify('info', `${res.deleted} transaction(s) supprimée(s).`);
    } catch {
      onNotify('error', 'Suppression impossible.');
    }
  }

  return (
    <section className="panel">
      <div className="panelhead">
        <div>
          <h3>Administration & Gouvernance</h3>
          <p>Gestion des comptes, sécurité, audit logs et versions du modèle ML</p>
        </div>
        <div className="tabbar inline">
          <button type="button" className={`tabpill ${tab === 'users' ? 'active' : ''}`} onClick={() => setTab('users')}>
            Utilisateurs ({users.length})
          </button>
          <button type="button" className={`tabpill ${tab === 'audit' ? 'active' : ''}`} onClick={() => setTab('audit')}>
            Audit Logs ({logs.total})
          </button>
          <button type="button" className={`tabpill ${tab === 'system' ? 'active' : ''}`} onClick={() => setTab('system')}>
            Modèles & Sécurité
          </button>
        </div>
      </div>

      {tab === 'users' && (
        <>
          <form onSubmit={handleCreateUser} className="adminform">
            <input
              type="text"
              required
              minLength={2}
              placeholder="Nom complet"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
            />
            <input
              type="email"
              required
              placeholder="email@domaine.com"
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="Mot de passe (8+ car.)"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
            <select value={newRole} onChange={(e) => setNewRole(e.target.value)}>
              <option value="analyst">Analyst</option>
              <option value="admin">Admin</option>
            </select>
            <button type="submit" className="primary smallbtn">
              <UserPlus size={14} /> Créer
            </button>
          </form>

          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Nom</th>
                  <th>Email</th>
                  <th>Rôle</th>
                  <th>Statut</th>
                  <th>Dernière connexion</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>#{u.id}</td>
                    <td>{u.name}</td>
                    <td>{u.email}</td>
                    <td>
                      <select
                        value={u.role}
                        disabled={u.id === currentUser.id}
                        onChange={(e) => handleRoleChange(u, e.target.value)}
                      >
                        <option value="analyst">analyst</option>
                        <option value="admin">admin</option>
                      </select>
                    </td>
                    <td>
                      <span className={`pill ${u.is_active ? 'normal' : 'fraud'}`}>
                        {u.is_active ? 'Actif' : 'Désactivé'}
                      </span>
                    </td>
                    <td>{u.last_login_at ? new Date(u.last_login_at).toLocaleString('fr-FR') : 'Jamais'}</td>
                    <td className="btnrow">
                      <button
                        type="button"
                        className="secondary smallbtn"
                        disabled={u.id === currentUser.id}
                        onClick={() => handleToggleActive(u)}
                      >
                        {u.is_active ? 'Désactiver' : 'Activer'}
                      </button>
                      <button
                        type="button"
                        className="ghostdanger smallbtn"
                        disabled={u.id === currentUser.id}
                        onClick={() => handleDeleteUser(u)}
                      >
                        <Trash2 size={13} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === 'audit' && (
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Utilisateur</th>
                <th>Action</th>
                <th>Ressource</th>
                <th>Détails</th>
                <th>IP</th>
              </tr>
            </thead>
            <tbody>
              {logs.items.map((log) => (
                <tr key={log.id}>
                  <td>{log.created_at ? new Date(log.created_at).toLocaleString('fr-FR') : '—'}</td>
                  <td>{log.user_email}</td>
                  <td><code>{log.action}</code></td>
                  <td>{log.resource_type} {log.resource_id ? `#${log.resource_id}` : ''}</td>
                  <td>{log.details || '—'}</td>
                  <td>{log.ip_address || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'system' && (
        <div className="stack">
          <div className="settingrow">
            <div>
              <b>Autoriser l’inscription publique</b>
              <p>Permet aux nouveaux analystes de créer un compte depuis la page de connexion.</p>
            </div>
            <button type="button" className="secondary" onClick={handleToggleRegistration}>
              {allowReg ? 'Activée (cliquer pour désactiver)' : 'Désactivée (cliquer pour activer)'}
            </button>
          </div>

          <div className="settingrow">
            <div>
              <b>Purger les transactions de test</b>
              <p>Supprime toutes les transactions, prédictions et alertes de la base.</p>
            </div>
            <button type="button" className="ghostdanger" onClick={handlePurgeTransactions}>
              <Trash2 size={14} /> Tout supprimer
            </button>
          </div>

          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Version ML</th>
                  <th>Algorithme</th>
                  <th>Dataset</th>
                  <th>PR-AUC</th>
                  <th>Statut</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {models.length > 0 ? (
                  models.map((m) => (
                    <tr key={m.id}>
                      <td>{m.version}</td>
                      <td>{m.algorithm}</td>
                      <td>{m.dataset_name} ({m.sample_count})</td>
                      <td>{m.metrics?.pr_auc ?? '—'}</td>
                      <td>
                        <span className={`pill ${m.is_active ? 'normal' : 'warn'}`}>
                          {m.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </td>
                      <td>
                        {!m.is_active && (
                          <button
                            type="button"
                            className="secondary smallbtn"
                            onClick={() => handleActivateModel(m.id)}
                          >
                            Activer
                          </button>
                        )}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="6" className="emptycell">
                      Aucune version ML enregistrée. Exécutez <code>machine_learning/train.py</code>.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}

