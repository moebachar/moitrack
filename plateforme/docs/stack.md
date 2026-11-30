# Plateforme moitrack — stack technique (décidée le 30 nov. 2026)

| Couche | Choix | Pourquoi |
|---|---|---|
| Interface | React + TypeScript, construit avec Vite | standard des produits web pros ; la maquette Claude Design s'y transpose presque directement |
| Style et composants | Tailwind CSS + shadcn/ui | composants soignés (tableaux, panneaux, onglets, dialogues), personnalisables par le design |
| Tableaux | TanStack Table | file d'alertes : tri, filtres, milliers de lignes |
| Graphiques | shadcn/ui Charts (sur Recharts) | même système de design que le reste de l'interface ; Apache ECharts gardé en réserve, seulement pour une frise très dense |
| Graphe | Sigma.js + Graphology | réseau interactif fluide (rendu WebGL) avec des milliers de nœuds |
| Données et navigation | TanStack Query + React Router | chargement, cache, liens entre pages |
| Serveur | FastAPI (Python) | lit directement les données du projet (Parquet, JSON, médias), comme le reste du pipeline |
| Verdicts, assignations, historique | SQLite (fichier local) | intégré à Python, aucun serveur à installer : adapté au prototype |

Dossiers : `plateforme/web` (interface), `plateforme/api` (serveur), `plateforme/docs` (conception).
Le serveur ne fait que LIRE les sorties du pipeline ; il n'écrit que dans sa propre base SQLite.
