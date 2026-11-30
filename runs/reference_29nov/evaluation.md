# Banc d'évaluation (protocole figé)

| Méthode | Bots étiquetés | Rappel@50 | Rappel@100 | Rappel@500 | Humains dans top 100 | PR-AUC (hasard) | Alertes : précision [IC95] | Fausses alertes humains [IC95] |
|---|---|---|---|---|---|---|---|---|
| Règles v1 | 10 | 0.7 | 0.7 | 0.9 | 29 | 0.463 (0.147) | 0.206 (0.103, 0.368) | 0.466 (0.343, 0.592) |
| Règles v2 | 10 | 0.7 | 0.7 | 0.9 | 29 | 0.463 (0.147) | 0.4 (0.198, 0.643) | 0.155 (0.084, 0.269) |
| IA complète | 10 | 0.0 | 0.0 | 0.4 | 2 | 0.379 (0.147) | — | — |
| IA sans profil | 10 | 0.4 | 0.4 | 0.4 | 3 | 0.435 (0.147) | — | — |

## Lots vérifiés à l'aveugle (part de bots MOI parmi les comptes tranchés)

| Lot : famille | Comptes | Bots MOI | Tranchés | Part [IC95] |
|---|---|---|---|---|
| verification_lot1_resultats:alerte | 26 | 3 | 19 | 0.158 (0.055, 0.376) |
| verification_lot1_resultats:candidat | 1 | 1 | 1 | 1.0 (0.207, 1.0) |
| verification_lot1_resultats:controle | 15 | 0 | 15 | 0.0 (0.0, 0.204) |
| verification_lot2_resultats:controle | 10 | 0 | 6 | 0.0 (0.0, 0.39) |
| verification_lot2_resultats:ia_top | 10 | 0 | 10 | 0.0 (0.0, 0.278) |
| verification_lot2_resultats:v1_seulement | 5 | 0 | 4 | 0.0 (0.0, 0.49) |
| verification_lot2_resultats:v2_alerte | 7 | 0 | 7 | 0.0 (0.0, 0.354) |
