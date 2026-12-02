# Plateforme web moitrack

Interface des analystes : Accueil · Alertes · fiche compte · Opérations · Réseau · Preuves · IA.
Design : Claude Design (système de design v2, thème clair). Conception : `docs/`.

## Lancer (une seule commande, un seul port)

```powershell
cd X:\moi_track
.venv\Scripts\python -m uvicorn plateforme.api.main:app --host 127.0.0.1 --port 8600
```

Puis ouvrir http://localhost:8600 (en SSH / VS Code à distance : transférer le port 8600).
Le démarrage prend environ 40 s (chargement des données et du texte lu dans les vidéos).

Le serveur sert l'interface déjà construite (`web/dist`). Après une modification de l'interface :

```powershell
cd plateforme\web ; npm install ; npm run build
```

Pour développer l'interface avec rechargement à chaud : `npm run dev` (http://localhost:5173, l'API reste sur 8600).

## Lien public pour le jury (démonstration)

Un lien https via Cloudflare, sans rien installer côté jury. Les données restent sur cette machine.

1. Une seule fois : `winget install --id Cloudflare.cloudflared`
2. Arrêter le serveur s'il tourne déjà, puis :
   `powershell -ExecutionPolicy Bypass -File plateforme\lancer_demo.ps1 -Code "votre-code"`
3. Donner au jury le lien `https://….trycloudflare.com` affiché, et le code.

Les visiteurs du lien saisissent le code une fois (gardé 7 jours dans leur navigateur), puis consultent en
**lecture seule** (`MOITRACK_ECRITURE_PUBLIQUE=1` pour les laisser donner des avis). L'équipe en local n'est pas
concernée. Le lien change à chaque lancement : le lancer le jour de la démo et laisser la fenêtre ouverte.

## D'où viennent les données

| Page | Source (lecture seule) |
|---|---|
| Alertes, fiche compte | `sorties/<dernier passage>/export/run.json` (le plus récent, ou `MOITRACK_PASSAGE=<nom>`) + `data/store/*.parquet` |
| Preuves | médias téléchargés (`data/media`, empreinte identique = même fichier), images clés, texte lu (OCR) et voix |
| Opérations | `verite_terrain/antibot4navalny_operations_2026.csv` (documentées) + opérations repérées par l'export ; captures d'experts |
| Réseau | `export/graphe.json` ; groupes suspects de `run.json` |
| IA | Qwen3-8B local via Ollama (`moitrack/llm.py` pour le lancer) ; réponses vérifiées : un renvoi inventé est retiré |

Passage affiché : celui nommé dans `sorties/plateforme.txt` (sinon l'export le plus récent). Si le passage change
pendant une session, un bandeau prévient l'analyste. Les heures sont affichées à l'heure de Paris.

## IA et démo

La carte graphique est partagée avec la lecture des vidéos (OCR, voix) : une question attend au plus 90 s
(`MOITRACK_IA_DELAI`), une seule à la fois ; sinon la page affiche « IA occupée » sans bloquer le reste.
Les réponses calculées sont gardées par passage et rendues instantanément ensuite. Avant une démo, quand la
carte est libre, pré-calculer les questions d'exemple et les synthèses (sans limite de temps) :

```powershell
.venv\Scripts\python -m plateforme.api.precalcul            # --question "…" pour en ajouter, --refaire pour recalculer
```

Le serveur n'écrit que dans `data/plateforme.sqlite` (avis, assignations, journal, synthèses) — hors de git :
ce sont des avis sur des comptes réels. Un nouveau passage exporté est pris en compte sans redémarrer.

## Équipe et profils

Copier `api/equipe.exemple.json` en `api/equipe.json` (hors de git) et y mettre les membres. Rôles :
Analyste (trie et donne son avis), Superviseur (idem + répartit), Lecteur (consulte, ne modifie rien).
Chacun choisit son profil en haut à droite (prototype : pas de mot de passe, usage local).

Cycle d'une alerte : Nouveau → En cours (assignée) → Décidé ; « Je ne sais pas » ou deux avis différents → À trancher.
Les avis restent dans la plateforme : ils ne sont PAS versés dans `verite_terrain/` (le lot 3 reste à l'aveugle).

## Technique

React + TypeScript (Vite), Tailwind CSS 4, primitives Radix (façon shadcn/ui), TanStack Query et Table,
Apache ECharts, Sigma.js + Graphology, React Router ; serveur FastAPI. Design v3 « style service public » (identité propre,
sans éléments de l'État) ; police Public Sans embarquée (fonctionne hors ligne) ; responsive (mobile, tablette, ordinateur).
Tests du garde-fou IA : `.venv\Scripts\python -m pytest -q tests/test_plateforme_ia.py`.
