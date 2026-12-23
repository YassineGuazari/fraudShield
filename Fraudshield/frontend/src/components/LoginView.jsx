import React, { useState } from 'react';
import { Lock, Mail, Moon, ShieldCheck, Sun, User } from 'lucide-react';
import { loginUser, registerUser } from '../api';

export default function LoginView({ allowRegistration, theme, onToggleTheme, onAuthenticated }) {
  const [mode, setMode] = useState('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const res =
        mode === 'register'
          ? await registerUser({ name, email, password })
          : await loginUser({ email, password });
      onAuthenticated(res.access_token, res.user);
    } catch (err) {
      setError(err.response?.data?.detail || 'Authentification impossible.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="authpage">
      <button
        type="button"
        className="themetoggle floating"
        onClick={onToggleTheme}
        aria-label="Basculer le thème"
      >
        {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
        <span>{theme === 'dark' ? 'Mode clair' : 'Mode sombre'}</span>
      </button>

      <div className="authcard">
        <div className="authbrand">
          <div className="brandicon">
            <ShieldCheck size={26} />
          </div>
          <div>
            <h1>FraudShield</h1>
            <p>Plateforme de détection de fraude bancaire</p>
          </div>
        </div>

        {allowRegistration && (
          <div className="authtabs">
            <button
              type="button"
              className={mode === 'login' ? 'active' : ''}
              onClick={() => {
                setMode('login');
                setError('');
              }}
            >
              Connexion
            </button>
            <button
              type="button"
              className={mode === 'register' ? 'active' : ''}
              onClick={() => {
                setMode('register');
                setError('');
              }}
            >
              Inscription
            </button>
          </div>
        )}

        {error && <div className="notice error">{error}</div>}

        <form onSubmit={handleSubmit} className="authform">
          {mode === 'register' && (
            <label>
              <span>Nom complet</span>
              <div className="fieldicon">
                <User size={16} />
                <input
                  type="text"
                  required
                  minLength={2}
                  placeholder="Ex. Nadia Benali"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>
            </label>
          )}

          <label>
            <span>Adresse email</span>
            <div className="fieldicon">
              <Mail size={16} />
              <input
                type="email"
                required
                placeholder="admin@fraudshield.local"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
          </label>

          <label>
            <span>Mot de passe</span>
            <div className="fieldicon">
              <Lock size={16} />
              <input
                type="password"
                required
                minLength={mode === 'register' ? 8 : 1}
                placeholder="••••••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
          </label>

          <button type="submit" className="primary fullwidth" disabled={busy}>
            {busy
              ? 'Vérification…'
              : mode === 'register'
                ? 'Créer un compte analyste'
                : 'Se connecter'}
          </button>
        </form>

        <div className="authfooter">
          <small>
            Accès sécurisé par JWT et chiffrement bcrypt.
            {!allowRegistration && ' Création de compte gérée par l’administrateur.'}
          </small>
        </div>
      </div>
    </div>
  );
}

