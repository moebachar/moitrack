# Inventaire des outils et des sources (état au 29 nov. 2026)

✅ utilisé · 🟡 en partie / préparé · ❌ pas utilisé

## 1. Orientation et sources d'analyste

| Outil / source | Utilisé ? | Description | Où dans le projet |
|---|---|---|---|
| Réunion avec P.-A. Chevalier (mentor VIGINUM, 10 nov. 2026) | ✅ | Recentrage : suivre un mode opératoire connu (MOI), intuition d'analyste → règles programmables, données réelles seulement | `CLAUDE.md` (objectif, feuille de route) |
| Rapport VIGINUM « Matriochka » (juin 2024) | ✅ | Description du MOI : semeurs, citeurs, faux reportages, cibles médias / fact-checkers | Source de la plupart des règles de `signatures/matriochka.yaml` |
| Rapport VIGINUM « Storm-1516 » (mai 2025) | ✅ | Annexes : 300 domaines CopyCop, médias de blanchiment, comptes, IP | `signatures/storm1516_iocs.yaml`, `moitrack/ioc.py` |
| VIGINUM GitHub « Rapports-Techniques » (STIX) — Matriochka | ✅ | Fichiers officiels d'indicateurs : 16 comptes X de Matriochka, 52 organisations visées | `verite_terrain/viginum_matriochka_*.csv` ; 5 comptes encore en ligne servent de vérité terrain |
| VIGINUM STIX — RRN, Portal Kombat, BIG | ❌ | Indicateurs d'autres MOI (domaines, canaux) | Téléchargés dans `data/externe/`, pas exploités |
| VIGINUM D3lta | ❌ (proposé) | Outil VIGINUM qui repère les textes presque identiques publiés par plusieurs comptes | Prochaine étape envisagée |
| VIGINUM DISARM-FR | ❌ | Vocabulaire français des tactiques de manipulation (cadre DISARM) | — |
| VIGINUM Doctrine OpenCTI | ❌ | Comment VIGINUM modélise un MOI en STIX | — |
| Rapport VIGINUM municipales 2026 | ❌ | Bilan des ingérences pendant les municipales | — |
| Antibot4Navalny (compte X) | ✅ | Veille bénévole : signale les opérations Matriochka, captures des fausses vidéos | 38 opérations datées, graines « expert », phrase-type de la campagne, posts signalés |
| Gnida Project | ✅ | Veille sur Storm-1516 | 11 domaines ajoutés aux indicateurs |
| The Insider | ✅ | Enquête sur Matriochka (« c'est vrai ? ») | Motifs de la règle `demande_verification` |
| ISD | 🟡 | Analyses de Matriochka (X, Bluesky, TikTok) | Citée en complément dans la signature, pas utilisée directement |
| Reset Tech « Monetized slopaganda » | ❌ | Programmes de monétisation et contenus politiques générés par IA | — |
| monetization.wtf | ❌ | Site lié à la piste de monétisation | Inaccessible (certificat invalide) |

## 2. Ressources fournies par le hackathon

| Outil / source | Utilisé ? | Description | Où dans le projet |
|---|---|---|---|
| Jeux Arcom (sondages « Les Français et l'information », fausses informations) | ❌ | Sondages d'opinion, pas de traces de diffusion | Contexte seulement (`docs/ressources_hackathon.md`) |
| Jeu OME (désinformation climatique TV/radio) | ❌ | Chiffres agrégés sur la télé et la radio | — |
| 13 jeux Arcep (télécoms) | ❌ | Réseaux, numéros, IPv6… hors sujet pour le défi 1 | — |
| Tremau DSA database | ❌ | Base sur l'application du DSA par les plateformes | — |
| Documents CNIL / LINC, délibération CNIL 2025 | ❌ | Cadre légal de la collecte de données | Contexte |
| Article ACM Kozik et al. 2026 (graphes contre la désinformation) | 🟡 | Outil voisin : graphe de CONTENUS, frises, résumés par LLM ; aucune mesure chiffrée | Lu (`docs/lecture_kozik_2026_graphe.md`) ; idée de frise reprise dans le rapport |
| Kątek et al. 2025 (réseaux de neurones sur graphe) | ❌ | Article cité par Kozik, utile pour notre IA sur graphe | À lire |
| Thèse de Marion Seigneurin (interfaces de contre-mesures, DSA) | ❌ | Ergonomie des contre-mesures | — |

## 3. Collecte de données

| Outil / source | Utilisé ? | Description | Où dans le projet |
|---|---|---|---|
| twscrape | ✅ | Bibliothèque qui lit X (posts, réponses, profils) avec un compte connecté | `collect_x.py`, `snowball.py`, `watch.py` |
| Compte X de l'utilisateur | ✅ | Compte utilisé par twscrape (risque de blocage accepté) | `data/x_accounts.db` |
| API publique Bluesky | 🟡 | Lecture de Bluesky sans compte | `collect_bluesky.py` écrit, jamais testé en réel |
| minet (médialab Sciences Po) | ❌ | Outil de collecte web, YouTube, Telegram… | — |
| Zeeschuimer | ❌ | Extension de navigateur qui capture les posts affichés | — |
| Claude web (navigateur de l'utilisateur) | ✅ | Tâches manuelles : vérifier les comptes cibles, lire les ressources, vérifier à l'aveugle les comptes (lots 1 et 2) | `targets/cibles_x.txt`, `docs/ressources_hackathon.md`, `verite_terrain/verification_lot*` |
| Chaînes Telegram sources | ❌ | Origine des contenus Matriochka | Hors périmètre |

## 4. Analyse des vidéos

| Outil | Utilisé ? | Description | Où dans le projet |
|---|---|---|---|
| OpenCV | ✅ | Extrait une image par seconde des vidéos (remplace ffmpeg, absent de la machine) | `video.py` |
| RapidOCR | ✅ | Lit le texte affiché dans les images (sans carte graphique) | `video.py` ; phrase-type et logos lus dans les vidéos des bots |
| imagehash | ✅ | Empreinte visuelle pour reconnaître la même vidéo chez plusieurs comptes | `video.py` ; même vidéo trouvée chez 2 comptes VIGINUM |
| ffmpeg, Tesseract | ❌ | Outils vidéo et OCR classiques | Absents de la machine, remplacés par OpenCV et RapidOCR |
| Transcription de la voix (Whisper…) | ❌ | Lire ce qui est DIT dans les vidéos | Évoquée, pas faite (les vidéos Matriochka sont surtout du texte à l'écran) |

## 5. Analyse, graphe, IA, affichage

| Outil | Utilisé ? | Description | Où dans le projet |
|---|---|---|---|
| Règles d'analyste (20, sourcées) | ✅ | Signes suspects tirés de VIGINUM et des cas réels de 2026 ; v1 et v2 | `detect.py`, `signatures/matriochka*.yaml` |
| pandas | ✅ | Tableaux de données | Partout |
| networkx (+ communautés de Louvain) | ✅ | Construit le graphe des comptes et cherche les groupes | `graph.py` |
| vis-network | ✅ | Affiche le graphe interactif dans le navigateur | `sorties/sortie_x/graphe.html` |
| Gephi | 🟡 | Logiciel de référence pour explorer les graphes | Fichier `graphe.gexf` exporté, pas encore ouvert dans Gephi |
| scikit-learn (régression logistique) | ✅ | IA prototype : apprend à partir du compte et de la moyenne de ses voisins | `learn.py` |
| Vrai réseau de neurones sur graphe (GNN) | ❌ (prévu) | IA qui apprend directement sur le graphe | Étape 3 de la feuille de route |
| Apprentissage fédéré | ❌ (plus tard) | Entraîner entre organismes sans partager les données | Étape 4 de la feuille de route |
| LLM local (Ollama, Bielik…) | ❌ (prévu) | Résumer chaque groupe suspect sans envoyer les données dehors | Idée tirée de l'article Kozik |
| jinja2 | ✅ | Fabrique le rapport HTML pour l'analyste | `report.py` |
| pytest | ✅ | Tests automatiques (26) | `tests/` |
| Claude Design | 🟡 | Figure « fait / prévu » pour la présentation | Prompt prêt (`docs/prompt_claude_design.md`) |
| GDELT, Graphika, Dataminr, Meltwater, Event Registry, Media Cloud | ❌ | Outils existants de veille médias | À citer dans un tableau comparatif pour le jury |
