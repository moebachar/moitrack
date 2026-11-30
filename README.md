# moitrack — suivre un mode opératoire informationnel connu (Matriochka)

Hackathon « Désinformation et Souveraineté démocratique » (Grand Palais, finale 2–4 déc. 2026), Challenge 1 —
équipe CESI LINEACT.

**Idée** (conseil du mentor VIGINUM) : ne pas chercher « la désinformation » en général, mais **suivre un mode
opératoire documenté** (Matriochka, Storm-1516) et rattacher automatiquement comptes, posts et médias à ce MOI,
avec **une explication sourcée par alerte**. Données **réelles** uniquement. Ce sont des **indices pour
l'analyste, jamais des verdicts**.

## Ce que fait l'outil

```
collecte (X, Telegram, Bluesky, Tumblr)  →  modèle de données unifié (Parquet)
   →  contenu des médias : texte à l'écran (OCR), voix (Whisper), empreintes visuelles (PDQ, DINOv2)
   →  règles sourcées (signature du MOI)  +  même texte (D3lta)  +  même vidéo / faux logo de média
   →  graphe hétérogène  →  GNN (peu d'étiquettes)  →  explication par un LLM local (Qwen3-8B)
   →  rapport HTML, export JSON, tableau de bord en direct
```

Résultats (protocole figé, `moitrack/evaluate.py`, détails et limites dans `docs/comptes_rendus.md`) :

| Méthode | PR-AUC (hasard 0,15) | Humains vérifiés dans le top 100 |
|---|---|---|
| GNN | **0,93** | **1** |
| PageRank personnalisé | 0,71 | 1 |
| Règles v2 | 0,46 | 29 |

À profondeur de collecte comparable : ROC-AUC GNN 0,92 contre 0,50 pour les règles. **À confirmer** sur le lot 3
vérifié à l'aveugle (les lots 1 et 2 ont montré que les signes de comportement ne généralisent pas ; seuls les
signes de CONTENU sont restés fiables).

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `moitrack/` | le code (voir le tableau des modules plus bas) |
| `signatures/` | signatures des MOI : règles lisibles, chaque règle cite sa source (rapport, page) ; indicateurs Storm-1516 |
| `verite_terrain/` | vérité terrain : comptes VIGINUM 2024, 39 opérations Antibot4Navalny 2026, étiquettes de l'analyste, lots vérifiés à l'aveugle, captures d'experts (`references_visuelles/`) |
| `targets/` | comptes cibles (médias, fact-checkers) et comptes experts |
| `docs/` | plan (`plan_next_level.md`), comptes rendus de chaque phase (`comptes_rendus.md`), ressources, prompts de vérification |
| `tests/` | 70 tests (jeux fictifs écrits à la main : ils vérifient le CODE, pas la qualité de détection) |
| `runs/reference_29nov/` | ligne de base figée de l'évaluation |
| `config/acces.local.exemple` | modèle du fichier d'accès aux plateformes |

**Pas dans le dépôt** (voir `.gitignore`) : les données collectées (`data/`, plusieurs Go, données
personnelles), les sorties des passages (`sorties/`), le LLM (`tools/ollama`), et surtout **les accès et
sessions** (`config/acces.local`, `config/*.session`, `data/x_accounts.db`). Les données se partagent à part,
par un canal sûr, entre membres de l'équipe.

## Installation (Windows, PowerShell)

```powershell
python -m venv .venv ; .venv\Scripts\Activate.ps1
pip install -r requirements.txt          # versions GPU imposées : torch 2.7.1+cu126, onnxruntime-gpu 1.19.2 (GTX 1080 / Pascal)
python -m pytest -q                      # 70 tests doivent passer
```

Accès aux plateformes : copier `config\acces.local.exemple` en `config\acces.local` et le remplir (jamais dans
un chat, jamais dans git). X : `twscrape --db data\x_accounts.db add_cookie <compte>` (cookies `auth_token` et
`ct0`). Telegram : une fois, `python -m moitrack.collectors.telegram --connexion` (code reçu par téléphone).

## Chaîne complète

```powershell
# 1. Collecte (budgets prudents et compteurs sur disque : moitrack/collectors/base.py)
python -m moitrack.snowball --seeds verite_terrain\graines_x.csv --targets targets\cibles_x.txt `
    --experts antibot4navalny --since 2026-11-26 --until 2026-12-01 --out data\raw_x_boule3.jsonl
python -m moitrack.collectors.telegram --depuis 2026-11-15 --chaines 50      # ≤ 50 chaînes par passage
python -m moitrack.collectors.tumblr --depuis-experts --store data\store --depuis 2026-11-01
# 2. Modèle unifié (toutes plateformes)
python -m moitrack.schema --raw data\raw_x_boule.jsonl data\raw_telegram.jsonl --out data\store
# 3. Médias : téléchargement puis extraction (reprenables)
python -m moitrack.media.store --store data\store
python -m moitrack.media.telegram_web --store data\store       # pages publiques t.me, sans compte
python -m moitrack.media.extract --passe ocr
python -m moitrack.media.extract --passe audio
# 4. Vision, même texte, graphe, GNN
python -m moitrack.vision.embed ; python -m moitrack.vision.dedup ; python -m moitrack.textdup
python -m moitrack.hetero ; python -m moitrack.gnn
# 5. Analyse complète : règles, graphe, IA, groupes, évaluation, rapport, export JSON
python -m moitrack.cli --raw data\raw_x_boule.jsonl --signature signatures\matriochka_v3.yaml `
    --labels verite_terrain\labels_analyste.csv --out sorties\sortie_v3
```

Chaque passage écrit ses KPI étape par étape dans `runs/<passage>/` et un export JSON documenté dans
`<sortie>/export/run.json` (pour une future page web).

## Tableau de bord en direct

```powershell
.venv\Scripts\streamlit run moitrack/dashboard.py        # → http://localhost:8501
```

Recalculé à partir des fichiers : tâches en cours (vitesse, temps restant), données par plateforme,
comparaison des méthodes, lots à l'aveugle, budgets anti-bannissement, avancement des phases. La page n'écoute
que sur la machine ; depuis un autre ordinateur : `ssh -L 8501:localhost:8501 <utilisateur>@<machine>` (ou
l'onglet « Ports » de VS Code Remote-SSH).

## Modules

| Module | Rôle |
|---|---|
| `collect_x.py`, `snowball.py` | collecte X (twscrape) ; boule de neige à partir de graines sûres et des posts signalés par des experts |
| `collectors/` | Bluesky, Telegram (lecture seule de chaînes publiques), Tumblr ; limiteur de débit commun |
| `normalize.py`, `schema.py` | format brut → tables unifiées (comptes, posts, médias, liens typés) ; identifiant de média stable |
| `media/` | téléchargement, OCR PP-OCRv5 (GPU), transcription faster-whisper, rattachement aux posts |
| `vision/` | empreintes PDQ + DINOv2, doublons entre comptes, gabarits, logos de médias usurpés, recherche par l'image à partir des captures d'experts |
| `textdup.py` | « même texte » entre comptes (reproduction de D3lta, VIGINUM) |
| `detect.py` | règles de la signature ; score = 1 − Π(1 − poids/10) ; preuve + source pour chaque signe |
| `graph.py`, `hetero.py` | graphe des comptes, groupes suspects ; graphe hétérogène pour le GNN |
| `learn.py`, `gnn.py` | IA simple (ligne de base) ; GNN hétérogène (pré-entraînement + positifs/non étiquetés) |
| `llm.py`, `llm_eval.py` | LLM local (Qwen3-8B via Ollama) : lecture structurée des récits, explication des groupes, techniques DISARM |
| `evaluate.py`, `verification.py` | banc d'évaluation figé ; vérification humaine à l'aveugle → étiquettes |
| `observe.py`, `dashboard.py`, `export.py`, `report.py` | KPI par étape, tableau de bord, export JSON, rapport HTML |
| `watch.py` | boucle temps réel (recollecte, nouvelles alertes) |

## Règles de l'équipe

- **Ne rien inventer** : chaque règle cite sa source (rapport, page) ; chaque chiffre vient d'un fichier.
- **Fiabilité avant rapidité** : tout changement de méthode est mesuré avant / après sur le même banc ; rien
  n'est réglé sur les données qui servent à l'évaluer ; une nouvelle version se valide sur un lot à l'aveugle.
- **Prudence avec les plateformes** : budgets de requêtes bas, lecture seule, arrêt automatique en cas d'attente
  imposée.
- **Données personnelles** : les comptes collectés sont surtout des personnes réelles ; données hors du dépôt,
  dépôt privé.
