# FraudShield — Documentation technique

FraudShield est une application web pédagogique de détection et de suivi des transactions bancaires potentiellement frauduleuses.

## Architecture

- **Frontend :** React, Vite, Axios et Recharts.
- **Backend :** FastAPI, SQLAlchemy et API REST.
- **Base de données :** MySQL 8 avec schéma SQL ; une configuration SQLite de repli est également prévue dans le backend.
- **Sécurité :** authentification JWT, mots de passe hachés avec bcrypt et rôles administrateur / analyste.
- **Machine Learning :** pipeline d'entraînement Random Forest avec Scikit-learn et imbalanced-learn.
- **Déploiement :** Docker Compose (MySQL, backend et frontend).

## Organisation des dossiers

```text
Fraudshield/
├── backend/
│   ├── app/             # API, configuration, sécurité, modèles et services
│   ├── tests/           # Tests backend et pipeline ML
│   ├── schema.sql       # Schéma MySQL
│   └── requirements.txt
├── frontend/
│   ├── src/             # Application React et composants
│   ├── package.json
│   └── Dockerfile
├── machine_learning/
│   ├── train.py
│   └── requirements.txt
├── docker-compose.yml
└── .env.example
```

## Démarrage avec Docker

Depuis ce dossier :

1. Copiez `.env.example` vers `.env`.
2. Remplacez les mots de passe et `JWT_SECRET_KEY` par des valeurs robustes et personnelles.
3. Lancez :

```bash
docker compose up --build -d
docker compose ps
```

- Frontend : http://localhost:5173
- API : http://localhost:8000
- Swagger : http://localhost:8000/docs

Pour arrêter :

```bash
docker compose down
```

## Dataset et entraînement ML

Le dataset attendu est **Credit Card Fraud Detection** (Kaggle) :

https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud

Téléchargez `creditcard.csv` et placez-le dans `machine_learning/dataset/creditcard.csv`. Le dataset n'est pas commité dans Git.

Puis :

```bash
cd machine_learning
pip install -r requirements.txt
python train.py
```

Le pipeline génère `backend/app/fraud_model.joblib` et `backend/app/model_metrics.json`. Redémarrez le backend après l'entraînement.

### État du modèle

Le code contient le pipeline Random Forest, mais aucun modèle entraîné n'est fourni dans le dépôt. Tant que l'entraînement n'a pas été exécuté et que les artefacts n'ont pas été générés, l'application fonctionne en **mode démo basé sur des règles**. Les scores de démonstration ne constituent pas des métriques ni des probabilités validées par un modèle ML.

## Tests

Backend :

```bash
cd backend
python -m pytest -v
```

Frontend :

```bash
cd frontend
npm install
npm test
npm run build
```

## Configuration et sécurité

Les valeurs de `.env.example` et les valeurs de repli de Docker Compose sont uniquement destinées au développement local. Définissez explicitement vos propres valeurs dans `.env`, notamment :

- `MYSQL_ROOT_PASSWORD`
- `MYSQL_PASSWORD`
- `JWT_SECRET_KEY`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`

Le compte administrateur initial est créé à partir de `ADMIN_EMAIL` et `ADMIN_PASSWORD` lors de l'initialisation de la base. Si un compte admin existe déjà dans la base persistante, modifier ces variables ne réinitialise pas automatiquement son mot de passe. Ne publiez jamais votre fichier `.env`.

Ce projet est un prototype académique et ne doit pas être utilisé pour prendre des décisions financières réelles.
