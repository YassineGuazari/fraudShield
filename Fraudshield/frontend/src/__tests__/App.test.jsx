import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import App from '../App';

vi.mock('../api', () => ({
  getStoredToken: vi.fn(() => ''),
  setStoredToken: vi.fn(),
  setUnauthorizedHandler: vi.fn(),
  fetchAuthConfig: vi.fn(async () => ({ allow_registration: false })),
  fetchMe: vi.fn(),
  fetchHealth: vi.fn(async () => ({
    status: 'ok',
    model_loaded: false,
    model_mode: 'demo_rule',
    database: 'mysql',
    allow_registration: false,
  })),
  fetchStats: vi.fn(async () => ({
    total: 2,
    normal: 1,
    frauds: 1,
    fraud_rate: 50,
    total_volume: 1000,
    amount_flagged: 900,
    avg_amount: 500,
    pending_alerts: 1,
    timeline: [],
    frauds_by_period: [],
    recent_transactions: [],
    recent_alerts: [],
  })),
  fetchAlerts: vi.fn(async () => []),
  loginUser: vi.fn(async () => ({
    access_token: 'jwt-test-token',
    user: { id: 1, name: 'Admin Test', email: 'admin@fraudshield.local', role: 'admin' },
  })),
  logoutUser: vi.fn(async () => ({})),
}));

describe('FraudShield Frontend', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('affiche la page de connexion et bascule le thème clair/sombre', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('FraudShield')).toBeInTheDocument();
    });
    const toggle = screen.getByRole('button', { name: /Basculer le thème/i });
    fireEvent.click(toggle);
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
  });

  it('connecte un administrateur et affiche la navigation complète dont Détection 30 variables', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Se connecter/i })).toBeInTheDocument();
    });

    fireEvent.change(screen.getByPlaceholderText('admin@fraudshield.local'), {
      target: { value: 'admin@fraudshield.local' },
    });
    fireEvent.change(screen.getByPlaceholderText('••••••••••••'), {
      target: { value: 'FraudShield!Admin2026' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Se connecter/i }));

    await waitFor(() => {
      expect(screen.getByText('Total transactions')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /Administration/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Modèle ML/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /^Détection$/i }));
    expect(screen.getByLabelText(/Time \(secondes\)/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Amount \(\$\)/i)).toBeInTheDocument();
    expect(screen.getByLabelText('V1')).toBeInTheDocument();
    expect(screen.getByLabelText('V28')).toBeInTheDocument();
  });
});

