import React, { useEffect, useState } from 'react';
import { BrainCircuit, CheckCircle2, Info } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { fetchMlInfo } from '../api';

export default function MlEvaluationPanel({ onNotify }) {
  const [info, setInfo] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    fetchMlInfo()
      .then((res) => {
        if (active) setInfo(res);
      })
      .catch(() => onNotify('error', 'Impossible de charger les métriques du modèle ML.'))
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [onNotify]);

  if (loading) {
    return (
      <section className="panel">
        <p>Chargement des informations Machine Learning…</p>
      </section>
    );
  }

  const mv = info?.active_version;
  const metrics = mv?.metrics;
  const eda = mv?.eda;
  const cm = metrics?.confusion_matrix;

  return (
    <div className="stack">
      <section className="panel">
        <div className="panelhead">
          <div>
            <h3>Évaluation du modèle Random Forest</h3>
            <p>
              Métriques réelles issues de l’entraînement sur le dataset Credit Card Fraud Detection.
            </p>
          </div>
          <span className={`tag ${info?.model_loaded ? '' : 'warn'}`}>
            {info?.model_loaded ? 'MODÈLE CHARGÉ' : 'MODÈLE NON ENTRAÎNÉ'}
          </span>
        </div>

        {!mv || !metrics ? (
          <div className="mlguide">
            <Info size={24} />
            <div>
              <b>Aucun résultat d’entraînement enregistré pour le moment</b>
              <p>
                Pour respecter l’intégrité scientifique, aucune métrique simulée n’est affichée.
                Téléchargez <code>creditcard.csv</code> depuis Kaggle (<code>mlg-ulb/creditcardfraud</code>),
                placez-le dans <code>machine_learning/dataset/creditcard.csv</code>, puis exécutez :
              </p>
              <pre>
                cd machine_learning{'\n'}
                python train.py
              </pre>
              <p>
                Redémarrez ensuite le backend : le fichier <code>fraud_model.joblib</code> et les
                métriques réelles (<code>model_metrics.json</code>) seront chargés automatiquement.
              </p>
            </div>
          </div>
        ) : (
          <>
            <div className="mlmeta">
              <span><CheckCircle2 size={15} /> Version active : <b>{mv.version}</b></span>
              <span>Algorithme : <b>{mv.algorithm}</b></span>
              <span>Dataset : <b>{mv.dataset_name}</b> ({mv.sample_count} lignes)</span>
            </div>

            <div className="cards six">
              <MetricBox label="Accuracy" value={`${(metrics.accuracy * 100).toFixed(2)}%`} />
              <MetricBox label="Precision" value={`${(metrics.precision * 100).toFixed(2)}%`} />
              <MetricBox label="Recall" value={`${(metrics.recall * 100).toFixed(2)}%`} />
              <MetricBox label="F1-Score" value={`${(metrics.f1_score * 100).toFixed(2)}%`} />
              <MetricBox label="ROC-AUC" value={metrics.roc_auc.toFixed(4)} />
              <MetricBox label="PR-AUC" value={metrics.pr_auc.toFixed(4)} />
            </div>

            <div className="twocol">
              <section className="subpanel">
                <h4>Matrice de confusion (Test : {metrics.test_samples} lignes)</h4>
                {cm && (
                  <div className="cmgrid">
                    <div className="cmcell ok">
                      <span>Vrais Négatifs (TN)</span>
                      <strong>{cm.tn}</strong>
                    </div>
                    <div className="cmcell warn">
                      <span>Faux Positifs (FP)</span>
                      <strong>{cm.fp}</strong>
                    </div>
                    <div className="cmcell err">
                      <span>Faux Négatifs (FN)</span>
                      <strong>{cm.fn}</strong>
                    </div>
                    <div className="cmcell ok">
                      <span>Vrais Positifs (TP)</span>
                      <strong>{cm.tp}</strong>
                    </div>
                  </div>
                )}
                {eda && (
                  <div className="edalist">
                    <div><span>Lignes brutes :</span><b>{eda.raw_rows}</b></div>
                    <div><span>Doublons supprimés :</span><b>{eda.duplicates_removed}</b></div>
                    <div><span>Taux de fraude dataset :</span><b>{eda.fraud_ratio_pct}%</b></div>
                    <div><span>Montant moyen fraude :</span><b>{eda.amount_fraud_mean} $</b></div>
                  </div>
                )}
              </section>

              <section className="subpanel">
                <h4>Importance des variables (Top 10)</h4>
                {metrics.top_features && metrics.top_features.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart data={metrics.top_features} layout="vertical" margin={{ left: 10, right: 16 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                      <XAxis type="number" stroke="var(--muted)" fontSize={11} />
                      <YAxis type="category" dataKey="feature" stroke="var(--muted)" fontSize={11} width={60} />
                      <Tooltip />
                      <Bar dataKey="importance" fill="#3e9cff" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <p>Non disponible.</p>
                )}
              </section>
            </div>
          </>
        )}
      </section>

      {info?.versions && info.versions.length > 0 && (
        <section className="panel">
          <div className="panelhead">
            <div>
              <h3>Historique des versions enregistrées</h3>
              <p>Traçabilité des entraînements Random Forest</p>
            </div>
            <BrainCircuit size={18} />
          </div>
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Version</th>
                  <th>Algorithme</th>
                  <th>Échantillons</th>
                  <th>PR-AUC</th>
                  <th>ROC-AUC</th>
                  <th>F1</th>
                  <th>Statut</th>
                </tr>
              </thead>
              <tbody>
                {info.versions.map((v) => (
                  <tr key={v.id}>
                    <td>{v.version}</td>
                    <td>{v.algorithm}</td>
                    <td>{v.sample_count}</td>
                    <td>{v.metrics?.pr_auc ?? '—'}</td>
                    <td>{v.metrics?.roc_auc ?? '—'}</td>
                    <td>{v.metrics?.f1_score ?? '—'}</td>
                    <td>
                      <span className={`pill ${v.is_active ? 'normal' : 'warn'}`}>
                        {v.is_active ? 'Active' : 'Archivée'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

function MetricBox({ label, value }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

