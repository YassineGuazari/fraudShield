# FraudShield — Plateforme Intelligente de Détection des Transactions Frauduleuses

Application Full-Stack complète : **React.js + Vite**, **FastAPI**, **MySQL 8 / SQLAlchemy**, **JWT + bcrypt**, et **Scikit-learn (Random Forest)**.

---

## Architecture du projet

```
FraudShield/
├── backend/
│   ├── app/
│   │   ├── main.py          # API REST FastAPI, middleware sécurité & rate limiting
│   │   ├── config.py        # Variables d'environnement
│   │   ├── database.py      # Connexion SQLAlchemy (MySQL / SQLite fallback)
│   │   ├── models.py        # ORM : users, transactions, predictions, alerts, audit_logs, model_versions
│   │   ├── security.py      # JWT HS256, hashage bcrypt, RBAC Admin/Analyst, audit
│   │   ├── bootstrap.py     # Compte admin initial & synchronisation des versions ML
│   │   ├── service.py       # Moteur de scoring Random Forest / mode démo
│   │   └── reports.py       # Synthèses périodiques et exports CSV, Excel (.xlsx), PDF
│   ├── tests/               # Tests unitaires, API, RBAC, exports et pipeline ML
│   ├── schema.sql           # DDL MySQL 8 complet (PK, FK, index)
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api.js           # Client Axios avec intercepteur JWT et téléchargements sécurisés
│   │   ├── App.jsx          # Shell principal, authentification, thème clair/sombre
│   │   ├── style.css
│   │   └── components/      # Dashboard, Détection 30 vars, Transactions, Alertes, Import CSV, ML, Rapports, Admin
│   ├── nginx.conf
│   ├── Dockerfile
│   └── package.json
├── machine_learning/
│   ├── train.py             # EDA, nettoyage, RandomOverSampler, RandomForest + RandomizedSearchCV
│   └── requirements.txt
├── docker-compose.yml       # Orchestration MySQL 8 + Backend + Frontend Nginx
└── .env.example
```

---

## Compte Administrateur Initial

Au premier démarrage du backend, un compte administrateur sécurisé est créé automatiquement (modifiable via `.env`) :
- **Email** : `admin@fraudshield.local` (variable `ADMIN_EMAIL`)
- **Mot de passe** : `FraudShield!Admin2026` (variable `ADMIN_PASSWORD`)

> Pensez à modifier `ADMIN_PASSWORD` et `JWT_SECRET_KEY` dans `.env` avant tout déploiement en production.

---

## 1. Exécution rapide avec Docker Compose (MySQL 8 inclus)

```bash
cp .env.example .env
docker compose up --build
```
- Frontend : http://localhost:5173
- Backend API / Swagger : http://localhost:8000/docs
- MySQL 8 : `localhost:3306` (base `fraudshield` initialisée avec `backend/schema.sql`)

---

## 2. Exécution locale (Développement)

### Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell :
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Optionnel : copier .env.example vers .env et renseigner DATABASE_URL MySQL
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Interface accessible sur http://localhost:5173.

---

## 3. Entraînement du modèle Machine Learning réel (Kaggle)

1. Téléchargez `creditcard.csv` depuis Kaggle :
   https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud
2. Placez le fichier dans `machine_learning/dataset/creditcard.csv`.
3. Exécutez :
```bash
cd machine_learning
pip install -r requirements.txt
python train.py
```
Le script réalise l'EDA, le nettoyage (doublons/NaN), le rééquilibrage (`RandomOverSampler`), la recherche d'hyperparamètres (`RandomizedSearchCV` sur PR-AUC), l'évaluation complète (Accuracy, Precision, Recall, F1, Confusion Matrix, ROC-AUC, PR-AUC) et sauvegarde :
- `backend/app/fraud_model.joblib`
- `backend/app/model_metrics.json`

Redémarrez ensuite le backend : le modèle Random Forest est chargé automatiquement et les métriques réelles apparaissent dans la page **Modèle ML**. En mode ML actif, les 30 variables (`Time`, `V1`…`V28`, `Amount`) sont strictement exigées sans recours à une heuristique.

---

## 4. Exécution des tests

### Backend (pytest : API, RBAC, exports, pipeline ML)
```bash
cd backend
.venv\Scripts\python.exe -m pytest -v
```

### Frontend (Vitest + React Testing Library)
```bash
cd frontend
npm test
npm run build
```
