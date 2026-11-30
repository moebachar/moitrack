# Contexte du projet (à lire en premier)

Hackathon « Désinformation et Souveraineté démocratique » (Grand Palais, décembre 2026), Challenge 1 :
détecter et caractériser la menace informationnelle. Équipe CESI LINEACT.

## Objectif (recentré après la réunion avec le mentor VIGINUM, P.-A. Chevalier, 10 nov. 2026)
Suivre un MODE OPÉRATOIRE INFORMATIONNEL (MOI) connu, et pas « la désinformation » en général :
rattacher automatiquement comptes, sites et comportements à un MOI documenté (Matriochka, Storm-1516),
avec une explication par alerte. Démarche du mentor : intuition d'analyste → la décomposer → règles programmables.
Le mentor ne croit pas aux données synthétiques : il faut des données réelles.

## Feuille de route
1. Règles tirées des rapports VIGINUM → liste de comptes suspects (fait, `moitrack/detect.py`).
2. L'analyste vérifie une partie → étiquettes (`labels.csv`).
3. GNN sur le vrai graphe (comptes, posts, posts cités, cibles, domaines), entraîné avec ces étiquettes
   et les règles comme étiquettes faibles ; doit tenir quand les règles cassent (ex. comptes piratés).
4. Plus tard : apprentissage fédéré entre organismes (les données ne peuvent pas être partagées).

## État actuel (26 nov. 2026, soir)
- Signature `signatures/matriochka.yaml` : 20 règles sourcées (dont 7 ajoutées en 2026 à partir de cas réels).
  Score = 1 − Π(1 − poids/10). Motifs appliqués sans accents et espaces facultatifs (OCR).
- Collecte X réelle OK (twscrape, compte personnel de l'utilisateur dans `data/x_accounts.db`) :
  `collect_x.py` (cibles), `snowball.py` (boule de neige priorisée), `video.py` (OCR + empreintes), `watch.py` (temps réel).
- Analyse : `detect.py` → `graph.py` (groupes suspects) → `learn.py` (IA prototype) → `report.py` (frise, groupes, IA).
- Vérité terrain : `verite_terrain/` (16 comptes VIGINUM 2024 dont 5 en ligne, graines, cas réels de nov. 2026).
- Résultats réels (`sorties/sortie_x/`, 2 boules de neige + OCR de 120 vidéos ; 47 649 posts, 34 478 comptes) :
  30 alertes, 7 groupes suspects expliqués (lien direct ou même post poussé), 4/6 comptes étiquetés retrouvés
  par les règles, 0 fausse alerte parmi les étiquetés. IA (rang pessimiste en cas d'ex æquo) : modèle complet
  saturé (~800 comptes à proba 1) ; modèle SANS signes de profil : 4/6 étiquetés dans le top 80 / 34 478.
  Preuves : même vidéo chez 2 comptes VIGINUM ; 2 comptes VIGINUM sous le même post @LeFildInfo (§5 de
  verite_terrain/premiers_cas_reels_nov2026.md). Candidat à vérifier : @ChangdarChayan.
- Tests : `.venv\Scripts\python -m pytest -q` (57 tests, jeux fictifs écrits à la main).
- Ressources du hackathon : `docs/ressources_hackathon.md`. Article lu : `docs/lecture_kozik_2026_graphe.md`.
  FINALE : 2–4 déc. 2026 au Grand Palais.

## Vérification à l'aveugle (27 nov.) — voir verite_terrain/premiers_cas_reels_nov2026.md §7
Lot 1 (Claude web) : alertes 3 bots MOI + 3 autres faux / 26 ; témoins 0 / 15. Évaluation règles sur 41 étiquetés :
précision 0,30, rappel 0,70. IA sans signes de profil : 7/10 bots confirmés dans le top 2 % (laisser-un-dehors).
Signes 2026 discriminants, signes 2024 (citeur, profil) non. Étiquettes : verite_terrain/labels_analyste.csv
(à passer avec --labels). `python -m moitrack.verification` importe un lot.

## Lot 2 à l'aveugle (28 nov.) — verite_terrain/premiers_cas_reels_nov2026.md §8
Sur 32 comptes neufs : alertes v2 0/7 bots, top IA 0/10, témoins 0/10 (3 autres faux). La v2 ne généralise pas.
Seuls les signes de CONTENU (recit_connu, video_aux_couleurs_d_un_media ; même texte/vidéo) n'ont touché aucun
humain vérifié. Ne pas présenter le 75 % du lot 1. Toute v3 devra être testée sur un lot 3.

## Plan « next level » VALIDÉ le 29 nov. — docs/plan_next_level.md (à suivre phase par phase)
Phases : 0 observabilité + banc d'évaluation → 1 schéma unifié → 3/4 extraction + vision robuste → 5 règles de
contenu → 2 plateformes (Bluesky, Telegram, Tumblr ; accès dans config/acces.local, jamais dans le chat) →
6 graphe hétérogène → 7 GNN (pré-entraînement + PU) → 8 LLM local Qwen3-8B (Ollama) → 9 export JSON → 10 lot 3.
Horizon : au-delà de la finale, qualité maximale. À la fin de chaque phase : compte rendu simple + KPI avant/après.
Machine : GTX 1080 8 Go (torch cu126 obligatoire), 16 Go RAM.

## Avancement du plan « next level » — TOUS LES CHIFFRES : tableau de bord local en direct (`.venv\Scripts\streamlit run moitrack/dashboard.py` → http://localhost:8501) ; récit : docs/comptes_rendus.md
- Phase 0 ✅ tableau de bord (`observe.py`, runs/), banc figé (`evaluate.py`), réf. `runs/reference_29nov/`.
- Phase 1 ✅ modèle unifié Parquet (`schema.py`, data/store) : 14 310 médias répertoriés.
- Phase 3 ⏳ médias téléchargés 99 % (data/media) ; OCR PP-OCRv5 GPU + Whisper GPU en cours
  (`media/extract.py` → data/media_ocr.jsonl, data/media_audio.jsonl ; relancer, c'est reprenable).
- Phase 4 ✅ code : PDQ + DINOv2 (`vision/embed.py`, `dedup.py` : 93 % au recadrage vs 13 % avant),
  gabarits (`templates.py`), logos OWLv2 + galerie (`logos.py`, galerie à construire quand l'extraction des
  vidéos des vrais médias est finie).
- Phase 5 ✅ code : signature v3 (`signatures/matriochka_v3.yaml`, à valider sur lot 3) ; D3lta reproduit
  (`textdup.py`) ; récits par similarité NON adoptés (calibrage négatif).
- Phase 6 ✅ graphe hétérogène (`hetero.py`, data/graph). Phase 7 ✅ premier GNN (`gnn.py`) : PR-AUC 0,925
  (règles 0,463) ; à profondeur de collecte comparable ROC-AUC 0,92 (règles 0,50).
- Phase 8 ⏳ LLM Qwen3-8B via Ollama portable en VULKAN (CUDA d'Ollama plante sur ce pilote) ; `llm.py`,
  évaluation `llm_eval.py` en cours.
- Phase 9 ✅ `export.py` (dernière étape du pipeline → <sortie>/export/run.json + graphe.json ; preuves.json).
- Phase 2 ⏳ accès OK (config/acces.local). Telegram : passage 1 = 48/673 chaînes ; médias par t.me public
  (`media/telegram_web.py`, sans compte). data/store = modèle UNIQUE multi-plateforme (X boules 1–3 + experts,
  Telegram, Bluesky : 75 369 posts, 25 279 médias). Tumblr : blogs supprimés en quelques jours → mode
  `--depuis-experts` (noms lus dans les captures d'experts). Boule 3 (26 nov.–1er déc.) = comptes neufs pour le lot 3.
- 30 nov. : identifiant de média STABLE (`schema.media_key`, numéro de vidéo X) + migration (`media/migrate_ids.py`).
- Recherche par l'image (`vision/recherche.py`) : mosaïques d'experts (verite_terrain/references_visuelles/) →
  vignettes → images clés proches (DINOv2) → comptes. Seuil 0,75 PROVISOIRE, à recalibrer sur l'index complet.
- Reste : finir extraction (+ médias Telegram) → relancer vision/dedup/textdup/hetero/GNN sur tout ; galerie de
  logos ; passages Telegram suivants (50 chaînes / jour) ; graines Tumblr ; phase 10 lot 3 à l'aveugle.
- Pièges machine : versions GPU imposées (requirements.txt) ; un heredoc Python sous Git Bash transforme
  les séquences « barre oblique inverse + n » et « + b » en vrais caractères : modifier le code avec Edit/Write.

## Faits utiles sur Matriochka (2026)
Comptes piratés depuis avril (la règle compte_recent devient moins fiable) ; actif sur X, Tumblr, Bluesky
(reprise le 10 avril) ; courriels aux fact-checkers usurpant Antibot4Navalny ; gonflement des vues.
Le message est souvent DANS la vidéo, pas dans le texte du post.

## Conventions
Répondre en français, simplement. Ne rien inventer : citer la source (rapport, page) de chaque règle.
Ce sont des indices, pas des verdicts : l'analyste décide.

## Dépôt et rangement
Dépôt git PRIVÉ : https://github.com/moebachar/moitrack (branche main). Jamais de secrets ni de données
collectées dans git (.gitignore : config/acces.local, *.session, data/x_accounts.db, data/, tools/, sorties/).
Sorties des passages : `sorties/<nom>/` (ancien sortie_* à la racine) ; KPI par passage : `runs/`.
