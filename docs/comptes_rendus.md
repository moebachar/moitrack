# Comptes rendus des phases du plan « next level » (docs/plan_next_level.md)

## Phases 0 et 1 — Tableau de bord, banc d'évaluation, modèle de données unifié (29 nov. 2026)

**Fait**
- `moitrack/observe.py` : chaque passage écrit `runs/<horodatage>_<nom>/` avec un `kpi.json` par étape, la
  traçabilité de 6 éléments réels (`verite_terrain/traceurs.csv`) et un récapitulatif `kpi_pipeline.md`.
- `moitrack/evaluate.py` : protocole figé, le même pour toutes les méthodes (rangs, rappel@k, humains dans le
  top, PR-AUC, alertes avec intervalles de Wilson, lots à l'aveugle).
- `moitrack/learn.py` : validation croisée en 5 plis sur bots ET humains vérifiés (avant : seuls les bots
  étaient testés hors entraînement, le taux de fausses alertes des humains était donc trop beau).
- `moitrack/schema.py` : tables communes à toutes les plateformes (comptes, posts, médias, liens typés,
  récits) en Parquet dans `data/store/`, avec contrôles de qualité.

**Ligne de base figée** (`runs/reference_29nov/evaluation.md`, 35 759 comptes, 10 bots et 58 humains étiquetés)

| Méthode | Rappel@100 | Humains dans le top 100 | PR-AUC (hasard 0,147) | Précision des alertes [IC95] | Fausses alertes chez les humains [IC95] |
|---|---|---|---|---|---|
| Règles v1 | 0,7 | 29 | 0,463 | 0,21 [0,10–0,37] | 0,47 [0,34–0,59] |
| Règles v2 | 0,7 | 29 | 0,463 | 0,40 [0,20–0,64] * | 0,16 [0,08–0,27] |
| IA complète | 0,0 | 2 | 0,379 | — | — |
| IA sans signes de profil | 0,4 | 3 | 0,435 | — | — |

\* v2 conçue en regardant le lot 1 : chiffre optimiste. Lots à l'aveugle : alertes v1 (lot 1) 3/19 bots,
alertes v2 (lot 2) 0/7, top IA (lot 2) 0/10, témoins 0/21.

**Modèle unifié sur les vraies données** : 50 752 posts, 35 968 comptes, 14 310 médias (10 623 photos,
2 509 vidéos = 58 h, 1 178 gifs), 119 926 liens typés ; 0 doublon, 0 post sans auteur connu, 97 % des
liens résolus.

**Ce que le tableau de bord a déjà révélé**
- Durées de vidéo 1 000 fois trop grandes (twscrape donne des millisecondes) → corrigé.
- Version de la signature non lue → corrigé.
- Couverture vidéo : 120 vidéos lues sur 3 563 posts vidéo (3,4 %) ; photos : 0 sur 10 623 → priorité de la phase 3.
- La détection prend 527 s sur 35 759 comptes : c'est l'étape la plus lente (acceptable : fiabilité d'abord).
- L'IA sans profil donne 0,0 au bot @AbdoPeace9 : elle le rate.

**Tests** : 35 (tous verts).

## Phase 3 (en cours) et phase 4 (en cours) — Extraction et vision robuste (30 nov. 2026)

**Carte graphique GTX 1080 opérationnelle** (après plusieurs essais : versions imposées dans requirements.txt) :
OCR PP-OCRv5 latin 0,14 s / image sur GPU (0,84 s sur processeur, résultats identiques) ; Whisper large-v3
3× plus rapide que le temps réel ; DINOv2 et OWLv2 sur GPU (PyTorch 2.7.1 cu126).

**Extraction (phase 3)** : téléchargement de tous les médias par priorité (14 212 uniques ; 89 supprimés ou
bloqués par X), OCR « piste de sous-titres » (relit une image seulement quand une zone change, fusionne les
lignes), transcription des voix. Sur la vidéo de @AbdoPeace9 : piste complète en 10 lignes (avant : un bloc
illisible), générique citant de vrais noms de la rédaction de 20 Minutes, fausse une « NE VOTEZ PAS POUR
GLUCKSMANN » incrustée, voix off qui récite le récit mot pour mot. 2 bugs trouvés et corrigés en route
(lignes perdues après un sous-titre ancien ; durées en millisecondes).

**Banc d'essai des doublons** (`data/vision/banc_doublons.json`) : 212 requêtes réelles (dont 12 images de
comptes confirmés), base de 4 335 images clés, 4 déformations. Première version du banc fausse (comptait les
vraies republications — 35,6 % des images ont une copie exacte ailleurs — comme des erreurs) → corrigée.

| Méthode | Recadrage 70 % | JPEG q25 | Réduction 50 % | Bandeau 15 % | Faux doublons |
|---|---|---|---|---|---|
| pHash (ancien) | 13 % | 100 % | 100 % | 98,5 % | ≤ 0,2 % |
| PDQ | 9 % | 100 % | 100 % | 100 % | ≤ 0,1 % |
| DINOv2 | **93 %** | 100 % | 100 % | 100 % | ≤ 0,3 % |

→ On garde PDQ (standard, partageable) + DINOv2 (recadrage). Logos : OWLv2 localise le faux logo « 20 min »
de la vidéo du bot en 1re position ; galerie de vrais logos à construire quand les vidéos des vrais médias
auront été extraites.

## Phase 5 (en cours) — Règles de contenu : ce qui marche et ce qui ne marche pas (30 nov. 2026)

**« Même texte » (reproduction de D3lta de VIGINUM, `moitrack/textdup.py`)** — D3lta ne s'installe pas sous
Windows (TensorFlow Text) : algorithme reproduit fidèlement (nettoyage, seuil copier-coller 0,693 de D3lta),
vecteurs multilingual-e5 à la place du Universal Sentence Encoder (seuils reformulation / traduction relevés et
marqués provisoires). Sur 39 163 textes réels : 509 paires entre comptes différents (197 copier-coller,
283 reformulations, 29 traductions). Les plus gros groupes sont BANALS (« Happy Thanksgiving », votes de fans
de K-pop) : un texte partagé n'est pas une preuve en soi → signe faible, à évaluer sur les humains vérifiés.
Le lien AVNEESH94972824 ↔ ChangdarChayan n'est pas un copier-coller : AVNEESH CITE (texte vide) le post de
ChangdarChayan → déjà vu par le graphe (citation).

**Bibliothèque de récits par similarité de sens (`moitrack/narratives.py`) — NON ADOPTÉE.** 138 récits
(38 opérations Antibot4Navalny + 100 exemples réels de comptes confirmés), e5 multilingue, calibrage en
laissant de côté chaque compte confirmé. Au seuil qui n'accuse aucun des 53 humains vérifiés ayant du texte
(0,943), rappel = 2/10 comptes confirmés ; un humain atteint 0,933, plus que @AbdoPeace9 (0,885). La
similarité « de sujet » ne sépare pas un militant qui parle de l'équipe Glucksmann d'un bot qui l'attaque.
→ On garde la phrase-type précise (0 humain touché), désormais appliquée aussi au texte lu dans les médias et
à la voix ; la reconnaissance de la STRUCTURE d'un récit (« accuse un membre de l'équipe X de Y ») est
renvoyée au LLM (phase 8).

**Réparé** : `verite_terrain/antibot4navalny_operations_2026.csv` ligne 24 (virgule non protégée).

## Phases 6 et 7 — Graphe hétérogène et GNN (30 nov. 2026, premier résultat)

**Graphe hétérogène (`moitrack/hetero.py`, `data/graph/`)** : 35 968 comptes, 50 752 posts, 14 212 médias,
529 domaines ; liens publie, répond à, cite, tague, lien vers, contient, média identique (PDQ + DINOv2),
même texte (D3lta), coordination temporelle (même action à ≤ 10 min, ≥ 2 fois : 890 paires).
**Bug trouvé par un test** : avec pandas 3, les dates sont en microsecondes ; la conversion en secondes était
fausse d'un facteur 1 000 et la fenêtre de « 10 min » durait 7 jours (21 408 paires « coordonnées » au lieu
de 890). Corrigé.

**GNN (`moitrack/gnn.py`)** : projection par type de nœud + 2 couches HeteroConv (SAGE) ; pré-entraînement
sans étiquettes (prédiction de liens masqués) ; ajustement positifs-non-étiquetés ; 5 plis stratifiés × 3
graines, notes hors pli ; mêmes mesures que le reste du projet (`data/graph/evaluation_gnn.md`).

| Méthode | Rappel@100 | Humains dans le top 100 | PR-AUC (hasard 0,147) |
|---|---|---|---|
| Règles v2 | 0,7 | 29 | 0,463 |
| IA logistique sans profil | 0,4 | 3 | 0,435 |
| PageRank personnalisé (ligne de base) | 0,5 | 1 | 0,706 |
| **GNN** | **0,7** | **1** | **0,925** |
| **GNN sans signes de profil** | 0,6 | 3 | 0,789 |

**Contrôle du biais de collecte** : les bots étiquetés sont des graines de la boule de neige (médiane 30 posts
collectés) alors que les humains vérifiés en ont peu (médiane 3). Test à profondeur comparable (10 bots contre
les 10 humains ayant ≥ 20 posts collectés) — ROC-AUC : règles v2 0,50 ; IA 0,57 ; PageRank 0,70 ; **GNN 0,92 ;
GNN sans profil 0,84**. Le GNN ne se contente pas de repérer les comptes très collectés. Effectifs petits :
le lot 3 à l'aveugle tranchera. Ce premier GNN n'a pas encore tout le contenu des médias (extraction en cours).

## Phase 8 (en cours) — LLM local souverain (30 nov. 2026)

Ollama portable (tools/ollama) + Qwen3-8B (5,2 Go, data/ollama_models). Le moteur CUDA d'Ollama plante sur
la GTX 1080 (pilote 566.36 trop ancien pour son code compilé, pas de code natif Pascal) → **moteur Vulkan**,
qui fonctionne. Garde-fous : schéma de réponse imposé ; citations [post:id] vérifiées (identifiant inventé =
rejeté) ; techniques DISARM choisies dans une liste FERMÉE (293 techniques du référentiel DISARM-FR de VIGINUM,
280 avec leur nom français, `data/externe/disarm_fr.csv`). Le LLM ne modifie aucun score.

Premier essai réel — post vidéo de @AbdoPeace9 (texte + texte lu à l'écran + voix) : accusation contre une
personne = oui (Jérôme Guedj), lien avec = Raphaël Glucksmann, média présenté comme source = **20 Minutes**
(déduit de l'OCR « 2min » et de la voix) ; post ordinaire (« Belle soirée au concert ») : rien.
Évaluation en cours sur les 68 comptes étiquetés (`moitrack/llm_eval.py`, 8 posts par compte).

**Évaluation du LLM sur les comptes étiquetés (`data/llm/`, 250 posts, 10 bots / 54 humains ayant du texte)**

| Critère | Bots repérés | Humains repérés à tort |
|---|---|---|
| v1 : accusation contre une personne + média présenté comme source | 2/10 | 6/54 (11 %) |
| v2 : + attribution au média venue du CONTENU du média (écran / voix) + le post ne dénonce pas | 2/10 | 3/54 (6 % [2–15 %]) |

Les 3 humains restants partagent une capture d'écran d'un VRAI article (Le Monde, BFM, Mediapart) : la
distinguer d'une fausse « une » exigerait de vérifier l'existence de l'article. Trouvaille : chez AVNEESH94972824,
le LLM lit une fausse « une » de La Croix datée du 24 nov. (signalée par Antibot4Navalny). Rappel faible : les
comptes VIGINUM 2024 diffusaient d'autres récits (« Banque de France ») et l'extraction des vidéos n'est pas
finie. → Le LLM sert d'EXPLICATION (qui, quoi, quel média imité) dans le rapport ; comme détecteur seul il est
trop faible ; sa lecture sera testée comme caractéristique supplémentaire du GNN (ablation). Critère v2 conçu
après la v1 sur les mêmes comptes : à valider sur le lot 3.

## Phase 2 (en cours) — Autres plateformes (30 nov. 2026)

**Limites officielles vérifiées et budgets prudents** (`moitrack/collectors/base.py`, compteurs gardés sur
disque dans `data/limites_debit.json`) : Bluesky (createSession 30/5 min, 300/jour ; 3 000 req/5 min/IP) →
1 seule connexion, session réutilisée, ≤ 1 req/s ; Tumblr (1 000/h, 5 000/jour par clé) → ≤ 1 req/8 s,
≤ 1 500/jour ; Telegram (aucune limite publiée, attentes forcées jusqu'à ~20 h rapportées) → ≤ 1 req/2 s,
≤ 50 chaînes par passage, jamais rejoindre une chaîne, arrêt total si attente > 5 min.

- **Bluesky** ✅ (`collectors/bluesky.py`) : connexion par mot de passe d'application, recherche de posts,
  réponses, citations, profils. Essai réel : 30 posts, 26 profils, 12 photos, en 4 requêtes.
- **Tumblr** ✅ code, ⚠️ résultat : l'API ne cherche que par TAG exact ; « glucksmann », « raphaël glucksmann »,
  « élection présidentielle » : rien de récent (dernier post 17 oct.–10 nov.), alors que la campagne y est
  signalée en novembre. Les blogs jetables « Sans titre » n'utilisent pas ces tags → il faut des noms de
  blogs repérés par des experts comme graines (comme pour X).
- **Telegram** ✅ code (`collectors/telegram.py`, graines : 673 chaînes publiques de CheckFirst 2025),
  en attente de la première connexion de l'utilisateur (code reçu par téléphone).
- `normalize.py` lit désormais X, Bluesky, Tumblr et Telegram dans le même modèle (testé). 62 tests.

**Suite (30 nov., matin)** — Telegram : 1er passage fait (48 chaînes, 2 introuvables, 7 958 messages,
98 requêtes). Modèle unifié multi-plateforme construit à part (`data/store_multi`) : 58 740 posts
(X 50 752, Telegram 7 958, Bluesky 30), 20 940 médias (dont Telegram 3 748 photos + 2 870 vidéos) ;
X inchangé par rapport à `data/store` (même nombre de posts). Il remplacera `data/store` au prochain passage.
**Médias Telegram** (`media/telegram_web.py`) : téléchargés par l'aperçu PUBLIC des chaînes (t.me), SANS le
compte de l'utilisateur (l'API aurait coûté des centaines de requêtes sur son compte) ; ≤ 1 requête / 1,5 s.
Essai sur 10 vidéos : 8 téléchargées, 1 trop grosse (miniature gardée), 1 supprimée. Passage complet lancé.

## Phase 9 ✅ — Export JSON documenté (30 nov. 2026)

- **Fait** : `moitrack/export.py` + dernière étape du pipeline (« export »). Relit les fichiers d'un passage
  (rien n'est recalculé) et écrit `<sortie>/export/run.json` (passage, règles sourcées, comptes retenus avec
  signes, preuves, scores et RANGS de chaque méthode — règles, IA, GNN, PageRank —, groupe, étiquette, lectures
  du LLM, raison de la sélection ; groupes, opérations, évaluation, KPI par étape, traçage) et
  `export/graphe.json` (sous-graphe des comptes retenus). Champ `_documentation` intégré. JSON strict (pas de NaN).
- Le pipeline écrit maintenant `preuves.json` (la preuve de chaque signe, avec sa source) : elle manquait
  aux fichiers, seul le rapport HTML l'avait.
- **Essai réel** (passage de référence v2) : 387 comptes retenus sur 35 759 (17 alertes, 68 étiquetés, tops
  100), 60 liens entre eux, 64 comptes avec lecture LLM, 0,5 Mo. Preuves vides sur ce vieux passage (antérieur
  à `preuves.json`) : elles seront là au prochain passage.
- Tests : 66 (nouveaux : export de bout en bout, téléchargement Telegram reprenable).

**Tumblr (30 nov.)** — Graines trouvées DANS nos données : une capture d'écran d'Antibot4Navalny
(x.com/i/status/2119949260137566214, 10 nov.) montre 5 blogs de l'opération (fausses vidéos DW, CNN, Euronews,
WSJ sur la fusillade de Cracovie). Lus automatiquement : l'OCR repère le nom placé à gauche de chaque bouton
« Follow » (5/5 trouvés, 0 mot parasite ; la 1re version, qui prenait tous les mots, en donnait 50).
Résultat : les 5 blogs sont SUPPRIMÉS (404), rien sur archive.org, leurs tags (#GoodPoleDeadPole) ont
disparu. → Sur Tumblr il faut agir vite : nouveau mode `--depuis-experts` (captures d'experts → noms → API →
collecte immédiate + 1 saut par les repartages), à lancer après chaque collecte des comptes experts
(`collect_x --seulement-leurs-posts`, 1 recherche). Graines : `verite_terrain/graines_tumblr.csv`.
Aucune nouvelle capture Tumblr depuis le 25 nov.
**Nouvelle opération repérée** (Antibot4Navalny, 26 nov.) : « l'USAID / des fonds liés aux Démocrates
s'ingèrent dans la présidentielle 2027 » (Glucksmann, Attal, Philippe) + 7 autres pays, 20 fausses vidéos ;
ajoutée à `antibot4navalny_operations_2026.csv` (39 opérations). Boule de neige X lancée dessus
(`data/raw_x_boule3.jsonl`) : comptes neufs pour le lot 3.

**Bug d'intégrité trouvé et corrigé (30 nov.)** — L'identifiant d'un média suivait l'adresse de la VARIANTE
vidéo choisie ; ce choix était passé de « la plus légère » (320p, celle téléchargée) à « ≈ 480p » après le
téléchargement. 2 422 vidéos X avaient donc deux identifiants : au prochain passage, le texte lu et la voix
de presque toutes les vidéos se seraient détachés de leur post, sans aucune erreur visible. Correction à la
racine : clé stable = numéro de la vidéo chez X (`schema.media_key`), test de non-régression ; migration des
fichiers déjà produits sans rien retélécharger (`media/migrate_ids.py`, copies `.avant_migration`) :
journal 2 416, OCR 1 591, voix 1 315, images clés 4 351 identifiants corrigés, 0 sans correspondance ;
les 14 212 médias X du modèle ont tous retrouvé leur état. `data/store` est maintenant le modèle unique
multi-plateforme (X + Telegram + Bluesky ; ancien : `data/store_x_29nov_anciens_ids`). Extraction et
téléchargements relancés, reprise vérifiée (0 média traité deux fois). 69 tests.
Telegram : 206 vidéos sur ~930 traitées sont trop grosses pour l'aperçu public (miniature seule).

## Préparation du lot 3 (30 nov., après-midi)

- **Protocole figé avant tout calcul** (`docs/protocole_lot3.md`, commit bfa9f0c) : familles v3, GNN, image,
  contrôle au hasard ; critère de succès décidé d'avance. Constructeur : `moitrack/lot3.py` (testé).
- **Extraction par priorité** : étiquetés → photos → vidéos suspectes → Telegram → reste (12 282 photos
  attendaient derrière ~3 000 vidéos peu utiles). Ce qui est lu ne change pas, seulement l'ordre.
- **Le GNN ne voyait pas le contenu lu** : les posts du modèle unifié n'avaient pas de `media_text` ; corrigé
  (2 179 posts avec texte de média à cette heure). Cache des plongements reconnu par empreinte du contenu.
- **Répétition du pipeline v3** (67 381 posts X, 48 947 comptes, 12 étapes sans erreur, détection 32 min) :
  export 348 comptes dont 296 avec preuves sourcées. Sur les comptes étiquetés : la v3 met en alerte 11 humains
  vérifiés pour 2 bots. Cause : `video_aux_couleurs_d_un_media` (9 humains / 58, 3 bots / 10) — avec plus de
  vidéos lues, on voit que de vrais humains partagent de VRAIS extraits de médias ; ni « écran seulement » ni
  « sans vidéos re-partagées » n'y change rien. Seuls `recit_connu` (2/0) et `reveil_brutal` (2/0) ne touchent
  aucun humain. → **v3.1** : ce signe et `tague_des_medias` ne déclenchent plus d'alerte seuls ; `recit_connu`
  reconnaît l'opération USAID du 26 nov. (phrases lues dans la capture d'expert, anglais seulement).
  Leçon : « 0 humain » sur un signe de contenu ne valait que pour le peu de médias lus à l'époque.

**Détection plus rapide et « même texte » (30 nov., soir)** — Détection 2× plus rapide à résultats strictement
identiques (comptes, scores, preuves, opérations vérifiés ligne à ligne) : boule 1 227 → 112 s, boule 3
341 → 173 s. « Même texte » (D3lta) lisait seulement le texte des posts : corrigé (texte des médias ajouté,
fonction commune `store_posts_with_media_text`). 1re passe, 3 plateformes : 13 771 posts avec texte de média,
2 626 paires entre comptes (copier-coller 1 225, reformulation 881, traduction 520 ; avant : 509).
47 paires entre plateformes : X ↔ Telegram (29, surtout des traductions : comptes X qui reprennent des chaînes
prorusses de la liste CheckFirst) ; X ↔ Bluesky surtout la MÊME personne sur les deux réseaux (bénin).
Même texte entre plateformes = piste, pas preuve. Seuils reformulation / traduction toujours provisoires.
