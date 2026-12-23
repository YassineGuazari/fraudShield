import axios from 'axios';

export const API_BASE = import.meta.env.VITE_API_URL || '/api';

const TOKEN_KEY = 'fraudshield_token';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || '';
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

const client = axios.create({
  baseURL: API_BASE,
  timeout: 25000,
});

client.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let unauthorizedHandler = null;
export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

client.interceptors.response.use(
  (res) => res,
  (error) => {
    if (error?.response?.status === 401 && unauthorizedHandler) {
      unauthorizedHandler();
    }
    return Promise.reject(error);
  },
);

async function downloadBlob(url, params, defaultFilename) {
  const clean = Object.fromEntries(
    Object.entries(params || {}).filter(([, v]) => v !== '' && v != null),
  );
  const response = await client.get(url, { params: clean, responseType: 'blob' });
  const blobUrl = URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = blobUrl;
  link.download = defaultFilename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(blobUrl);
}

// Health & Auth
export const fetchHealth = async () => (await client.get('/health')).data;
export const fetchAuthConfig = async () => (await client.get('/auth/config')).data;
export const loginUser = async (payload) => (await client.post('/auth/login', payload)).data;
export const registerUser = async (payload) => (await client.post('/auth/register', payload)).data;
export const logoutUser = async () => (await client.post('/auth/logout')).data;
export const fetchMe = async () => (await client.get('/auth/me')).data;

// Dashboard
export const fetchStats = async (params = {}) => {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== '' && v != null),
  );
  return (await client.get('/dashboard/stats', { params: clean })).data;
};

// Transactions & Détection
export const fetchTransactions = async (params = {}) => {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== '' && v != null),
  );
  return (await client.get('/transactions', { params: clean })).data;
};

export const fetchTransactionDetail = async (id) =>
  (await client.get(`/transactions/${id}`)).data;

export const predictTransaction = async (payload) =>
  (await client.post('/transactions/predict', payload)).data;

export const uploadCsv = async (file) => {
  const form = new FormData();
  form.append('file', file);
  return (await client.post('/transactions/upload', form)).data;
};

export const downloadTransactionsExport = (format, params = {}) =>
  downloadBlob(
    '/transactions/export',
    { ...params, format },
    `fraudshield-transactions.${format}`,
  );

// Alertes
export const fetchAlerts = async (params = {}) => {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== '' && v != null),
  );
  return (await client.get('/alerts', { params: clean })).data;
};

export const updateAlert = async (id, payload) =>
  (await client.put(`/alerts/${id}/status`, payload)).data;

// Machine Learning
export const fetchMlInfo = async () => (await client.get('/ml/info')).data;

// Rapports
export const fetchReportsSummary = async (params = {}) => {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== '' && v != null),
  );
  return (await client.get('/reports/summary', { params: clean })).data;
};

export const downloadReportExport = (format, params = {}) =>
  downloadBlob(
    '/reports/export',
    { ...params, format },
    `fraudshield-rapport-${params.period || 'daily'}.${format}`,
  );

// Administration
export const fetchAdminUsers = async () => (await client.get('/admin/users')).data;
export const createAdminUser = async (payload) => (await client.post('/admin/users', payload)).data;
export const updateAdminUser = async (id, payload) =>
  (await client.put(`/admin/users/${id}`, payload)).data;
export const deleteAdminUser = async (id) => (await client.delete(`/admin/users/${id}`)).data;
export const fetchAuditLogs = async (params = {}) => {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== '' && v != null),
  );
  return (await client.get('/admin/audit-logs', { params: clean })).data;
};
export const fetchAdminModels = async () => (await client.get('/admin/models')).data;
export const activateAdminModel = async (id) =>
  (await client.put(`/admin/models/${id}/activate`)).data;
export const fetchAdminSettings = async () => (await client.get('/admin/settings')).data;
export const updateAdminSettings = async (payload) =>
  (await client.put('/admin/settings', payload)).data;
export const clearTransactions = async () => (await client.delete('/transactions')).data;
