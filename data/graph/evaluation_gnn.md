# Banc d'évaluation (protocole figé)

| Méthode | Bots étiquetés | Rappel@50 | Rappel@100 | Rappel@500 | Humains dans top 100 | PR-AUC (hasard) | Alertes : précision [IC95] | Fausses alertes humains [IC95] |
|---|---|---|---|---|---|---|---|---|
| GNN | 10 | 0.6 | 0.7 | 0.9 | 1 | 0.925 (0.147) | — | — |
| GNN sans profil | 10 | 0.6 | 0.6 | 0.8 | 3 | 0.789 (0.147) | — | — |
| PageRank personnalisé | 10 | 0.3 | 0.5 | 0.8 | 1 | 0.706 (0.147) | — | — |
