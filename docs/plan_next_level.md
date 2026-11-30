# Plan « moitrack au niveau supérieur » — cas d'usage : Matriochka

## Contexte
La base marche de bout en bout (collecte X, 20 règles sourcées, OCR vidéo, graphe, IA prototype, rapport,
vérification à l'aveugle). Mais les lots 1 et 2 ont montré la limite : sur des comptes neufs, 0 bot dans les
alertes v2 et dans le top IA. Les signes de COMPORTEMENT (profil, tags, vues) touchent aussi de vrais militants ;
seuls les signes de CONTENU propres à la campagne (phrase-type, faux logo, même vidéo) n'ont touché aucun humain.
Objectif : faire monter les KPI de l'outil, mesurés honnêtement, en investissant là où le signal existe
(contenu, coordination, multi-plateforme), avec un vrai GNN et un LLM, et avec une visibilité complète sur
chaque étape. Le pitch présente le projet en général ; la démo reste sur Matriochka.

## Diagnostic : points faibles constatés (mesurés le 29 nov.)
| Partie | Point faible | Chiffre |
|---|---|---|
| Collecte | X seulement ; la recherche X cache les bots ; dépend des graines | 50 752 posts, 35 857 comptes, 1 plateforme |
| Extraction | Photos jamais analysées (les fausses « unes » sont des IMAGES) | 0 / 7 563 photos |
| Extraction | Vidéos peu lues, son jamais écouté | 120 / 2 404 vidéos (5 %), 0 transcription |
| Vision | Naïve : 1 image/s, logo = nom lu par l'OCR (rate « FT », « F » stylisés), pHash fragile au recadrage | — |
| Règles | Signes de comportement non fiables ; récits = 1 regex Glucksmann ; 38 opérations Antibot non exploitées pour les récits ; pas de « même texte » (D3lta) | v2 : 0/7 sur comptes neufs |
| Graphe | Nœuds = comptes seulement ; liens non typés pour l'IA ; pas de temps ; pas de nœuds média / récit | — |
| IA | Régression logistique ; peu d'étiquettes ; modèle complet saturé (~800 ex æquo) | 10 bots, 58 humains confirmés |
| Rapport | HTML statique, pas de sortie structurée pour une future page web | — |
| Pilotage | Pas de KPI par étape, pas de traçabilité de la donnée | — |

## Principes (s'appliquent à chaque phase)
1. **Mesurer avant / après** chaque phase avec le même banc d'évaluation (phase 0). Pas d'approximation pour
   aller vite (fiabilité d'abord) ; rien n'est réglé sur les données qui servent à l'évaluer.
2. **Visibilité** : chaque étape écrit `runs/<run>/<étape>/kpi.json` + un échantillon de traçabilité (les
   mêmes posts réels suivis de la source au rapport, ex. le post de @AbdoPeace9). Un tableau `kpi_pipeline.md`
   récapitule tout, y compris les flux entre étapes (entrées → sorties, pertes, taux de couverture).
3. **Compte rendu à l'utilisateur** à la fin de chaque phase : 5 lignes simples (fait, KPI avant/après,
   un exemple réel, limites).
4. Chaque nouvelle règle a une source (rapport, page) ; l'analyste décide ; les scores « IA générée » ne
   sont jamais des verdicts (fiabilité faible prouvée en conditions réelles).

## Phases

### Phase 0 — Observabilité et banc d'évaluation (d'abord, pour mesurer tout le reste)
- `moitrack/observe.py` : identifiant de passage, KPI par étape, échantillon de traçabilité, `kpi_pipeline.md`.
- `moitrack/evaluate.py` : protocole unique et figé —
  rappel des graines en laisser-un-dehors (rang, recall@50/100/500), taux de fausses alertes sur les humains
  vérifiés, précision@k sur lots à l'aveugle (intervalle de Wilson), PR-AUC, ablations
  (règles → +vision → +coordination → +GNN). Ligne de base figée : v1 et v2 actuelles.
- Réutilise : `verification.build_lot/merge/summary`, `cli.collected_labels`, `learn.run` (comme ligne de base).

### Phase 1 — Modèle de données unifié (socle de tout le reste)
- `moitrack/schema.py` : tables Parquet communes à toutes les plateformes — `accounts`, `posts`, `media`,
  `media_features`, `edges` (typés, horodatés), `narratives` ; identifiants `plateforme:id`. Le JSONL brut reste
  la source de vérité (relançable).
- Réutilise le parsing X de `normalize.py` (`_x_post`, `_x_profile`, `_x_visible_text`) et Bluesky existant.
- KPI : lignes par table, champs vides, doublons, cohérence des liens.

### Phase 2 — Collecte multi-plateforme
Plateformes documentées pour Matriochka en 2025–2026 : X, Bluesky (ISD, CheckFirst, Clemson), Telegram
(« hub de diffusion », CheckFirst), TikTok (ISD), Tumblr (Antibot4Navalny, nov. 2026 : campagne Glucksmann).
Facebook / Instagram : non documentés et accès réservé aux chercheurs agréés → écartés.
- **Bluesky** : `atproto` avec mot de passe d'application (la recherche publique renvoie souvent 403) +
  Jetstream (flux temps réel sans compte). Porte `collect_bluesky.py`.
- **Telegram** : Telethon sur les chaînes publiques (graines : `channels.txt` de CheckFirst) → c'est là que
  les vidéos apparaissent en premier ; permet de relier un même média entre plateformes.
- **Tumblr** : API v2 officielle (`pytumblr`, clé gratuite), recherche par tags / comptes « Sans titre ».
- **X** : boule de neige relancée avec les nouveaux bots confirmés comme graines ; téléchargement de TOUS
  les médias des comptes suspects et d'un échantillon témoin.
- Liaison inter-plateformes : même média (empreinte) ou même texte sur deux plateformes = preuve forte.
- KPI : posts/comptes/médias par plateforme, couverture des graines connues, erreurs et limites de débit.

### Phase 3 — Extraction de contenu structurée (texte, image, vidéo, son)
- `moitrack/media/` : stockage des médias par empreinte (cache, pas de double téléchargement).
- Image : OCR PP-OCRv5 (latin + cyrillique, via RapidOCR/ONNX) — couvre les fausses « unes ».
- Vidéo : images clés aux changements de plan (PySceneDetect) + ~2 images/s ; fusion du texte d'une image à
  l'autre en une « piste de sous-titres » par vidéo ; cas difficiles → petit modèle vision-langage local.
- Son : transcription faster-whisper large-v3 (int8, GPU) ; repérage des locuteurs (pyannote).
- Sortie : `media_features` (texte lu, transcription, images clés, empreintes, langue) pour 100 % des médias
  du périmètre (≈ 7 500 photos + 2 400 vidéos).
- KPI : % de médias traités, caractères lus par média, taux d'erreur OCR sur un banc annoté, temps par média.

### Phase 4 — Vision robuste (notre contribution : rien d'existant pour les faux logos de médias)
- **Usurpation de média** : galerie de référence (~25 médias imités : BFM, Le Monde, France 24, Euronews, DW,
  20 Minutes, BBC… extraits de vraies images) ; détection à 2 signaux indépendants : (1) OWLv2 guidé par
  image / détecteur affiné, (2) similarité DINOv2 avec la galerie, + (3) nom lu par l'OCR. Alerte seulement si
  le compte qui publie n'est pas ce média.
- **Gabarits** : plongements DINOv2 des images + regroupement HDBSCAN → « même gabarit que les vidéos
  confirmées » (la campagne recycle ses mises en page).
- **Doublons robustes** : PDQ (copies réencodées) + DINOv2/SSCD dans FAISS (résiste au recadrage), remplace pHash.
- **Autres indices documentés par ISD** : QR codes, voix clonées d'experts (transcription + nom de la
  personnalité + logo d'université) — indices, pas verdicts.
- **Banc d'essai vision** (vérité terrain réelle) : médias des bots confirmés + captures Antibot4Navalny,
  logos annotés à la main ; robustesse testée par transformations (recadrage, réencodage) de ces vrais médias.
- KPI : précision / rappel des logos, faux logos sur les vidéos des vrais médias, rappel des doublons
  après recadrage, gabarits retrouvés.

### Phase 5 — Règles de contenu négligées (sourcées, évaluées une par une)
Candidates : fausse « une » / couverture de magazine (image) ; logo usurpé dans les images ; « même texte »
entre comptes (D3lta de VIGINUM) ; même média entre comptes / plateformes ; **bibliothèque de récits**
(38 opérations Antibot + rapports CheckFirst / ISD, comparaison par plongements multilingues BGE-M3 au lieu
d'une regex) ; tags ciblant spécifiquement des **fact-checkers et médias** (et non des élus) ; usurpation
d'identité de journaliste (Bluesky) ; publication en rafales coordonnées (fenêtres de temps, répétition ≥ 2).
Les signes de comportement restent dans le score mais ne déclenchent plus d'alerte seuls.
- KPI par règle : taux chez les bots confirmés vs chez les 58 humains vérifiés (objectif : ≈ 0 humain).

### Phase 6 — Graphe hétérogène et structuration
- Nœuds : compte, post, média (groupe d'empreintes), récit, domaine, gabarit, plateforme.
- Liens typés et horodatés : publie, répond, cite, tague, partage le même média, même texte (D3lta), même
  gabarit, correspond au récit, lien vers domaine, coordination temporelle (même action à moins de τ, ≥ r fois).
- Caractéristiques des nœuds séparées par famille (profil / comportement / contenu / vision) pour les ablations.
- Export PyG `HeteroData` + Parquet. KPI : nœuds et liens par type, % de comptes avec contenu analysé.

### Phase 7 — GNN à grande échelle (méthodes validées, adaptées au peu d'étiquettes)
- Pré-entraînement **sans étiquettes** sur tout le graphe hétérogène (DGI / GraphMAE, dans PyG).
- Ajustement avec peu d'étiquettes : RGCN / HGT (famille BotRGCN), apprentissage **positifs-non-étiquetés**
  (bots confirmés vs humains vérifiés + non étiquetés), étiquettes faibles agrégées à la Snorkel, gardées à
  part pour éviter la circularité.
- Lignes de base comparées : PageRank personnalisé depuis les graines, composantes de coordination,
  régression logistique actuelle. On garde le GNN (ou un ensemble) seulement s'il bat les lignes de base.
- Explication par compte : voisins et liens qui pèsent le plus (GNNExplainer) → rapport.
- Technique : `torch 2.7.1+cu126` (dernier support GTX 1080) + `torch_geometric 2.7`, repli CPU.
- KPI : rappel des graines (laisser-un-dehors), faux positifs sur humains vérifiés, PR-AUC, gain vs lignes de base.

### Phase 8 — LLM local (souverain), qui croise toutes les parties
- Qwen3-8B (version française si possible) en Q4 via Ollama / llama.cpp, sur la GTX 1080 ; rien ne sort.
- Rôles : (entrée) extraire le récit structuré de chaque post / texte lu / transcription (qui est accusé, de
  quoi, quel média imité) ; (vision) vérifier la cohérence logo ↔ texte ; (graphe / GNN) expliquer chaque
  groupe suspect à partir de ses preuves ; (détection) proposer les techniques DISARM (référentiel DISARM-FR de
  VIGINUM) et l'opération Antibot correspondante ; (rapport) section dédiée « Analyse LLM ».
- Garde-fous : chaque affirmation cite des identifiants de posts vérifiés automatiquement ; le LLM suggère,
  il ne change pas les scores sauf si une ablation prouve un gain.
- KPI : % de citations valides, exactitude de l'extraction de récit sur les cas confirmés.

### Phase 9 — Sorties structurées (la page web viendra dans la phase de finalisation)
- `export/` : JSON documentés (passage, comptes, preuves, groupes, récits, graphe, KPI, traçabilité), prêts à
  alimenter une page web interactive. Le rapport HTML actuel reste en secours.

### Phase 10 — Évaluation finale
- Lot 3 à l'aveugle (comptes jamais vus, via Claude web) + protocole de la phase 0 → KPI finaux vs v1/v2.

## Décisions validées avec l'utilisateur (29 nov.)
- Horizon : **au-delà de la finale**, qualité maximale (pas de version bâclée pour tenir la date).
- Plateformes : **X + Bluesky + Telegram + Tumblr**. TikTok, Facebook, Instagram écartés.
  Les accès (mot de passe d'application Bluesky, api_id / api_hash Telegram, clé Tumblr) sont saisis par
  l'utilisateur dans un fichier local `config/acces.local` (jamais dans le chat, jamais partagé), comme pour X.
- LLM : **local, Qwen3-8B via Ollama** sur la GTX 1080 (souverain).
- Visibilité totale (compte rendu simple + KPI à chaque étape) ; les **vérifications à l'aveugle restent**
  (lot 3) pour mesurer honnêtement la précision.

## Ordre et priorités
0 → 1 → 3/4 (contenu et vision : là où le signal est prouvé) → 5 → 2 (plateformes) → 6 → 7 → 8 → 9 → 10.
Chaque phase est terminée, testée et mesurée avant la suivante, avec un compte rendu court.

## Fichiers
- Nouveaux : `moitrack/observe.py`, `evaluate.py`, `schema.py`, `collectors/{bluesky,telegram,tumblr}.py`,
  `media/{store,ocr,video,audio,logos,dedup,templates}.py`, `narratives.py`, `coordination.py`, `hetero.py`,
  `gnn.py`, `llm.py`, `export.py`, `signatures/matriochka_v3.yaml`.
- Modifiés : `detect.py` (règles de contenu), `graph.py`, `cli.py`, `report.py`, `requirements.txt`, `README.md`,
  `CLAUDE.md`. Gardés comme lignes de base : `learn.py`, `matriochka_v1.yaml`, `matriochka.yaml` (v2).

## Vérification
- Tests pytest par module (les 26 actuels doivent rester verts) ; tests sur vrais échantillons quand possible.
- Passage complet → `runs/<run>/kpi_pipeline.md` comparé à la ligne de base v1/v2.
- Banc vision annoté ; laisser-un-dehors sur les graines ; faux positifs sur les 58 humains ; lot 3 à l'aveugle.
