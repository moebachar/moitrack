# Plateforme moitrack — conception fonctionnelle (v1, 6 pages)

Plateforme web pour une **équipe d'analystes** (type VIGINUM) qui suit un mode opératoire informationnel connu
(Matriochka, Storm-1516) sur **X, Telegram, Bluesky et Tumblr**. Interface **en français**. Prototype : pas
d'authentification réelle, données locales. Chaque alerte est un **indice expliqué et sourcé**, jamais un verdict :
c'est l'analyste qui décide.

Source des données : l'export JSON du pipeline (`sorties/<passage>/export/run.json`, `graphe.json`), le modèle de
données (`data/store`), les médias et images clés (`data/media`, `data/keyframes`), la vérité terrain
(`verite_terrain/`), les signatures (`signatures/`), les KPI de passage (`runs/`).

## 1. Profils (prototype : choix du profil à l'ouverture, sans mot de passe)

| Profil | Peut |
|---|---|
| Analyste | trier les alertes, ouvrir les fiches, donner un verdict, commenter, s'assigner une alerte |
| Superviseur | tout ce que fait l'analyste + assigner des alertes, trancher les désaccords, voir l'activité de l'équipe |
| Lecteur (démo, jury, partenaire) | tout voir, rien modifier |

## 2. Cycle de vie d'une alerte

`Nouvelle` → `En revue` (assignée à un analyste) → `Décidée` (verdict : bot MOI / humain / autre faux compte /
indécidable) → `Close`. Si deux analystes donnent des verdicts différents : `Contestée`, le superviseur tranche.
Tout est historisé (qui, quoi, quand, commentaire). Les verdicts « bot MOI » et « humain » deviennent des
étiquettes pour le prochain entraînement (fichier d'étiquettes exporté). Stockage : un simple fichier local.

## 3. Éléments présents partout

- **Barre latérale** : les 6 pages, compteur sur « Alertes » (nouvelles, à moi, à trancher).
- **Filtre plateforme global** : Toutes / X / Telegram / Bluesky / Tumblr (gardé d'une page à l'autre).
- **Recherche globale** : pseudo, lien de post, média, opération, personne visée → résultat direct.
- **Fraîcheur des données** : dernier passage du pipeline, dernière collecte par plateforme.
- **Notifications** : nouvelles alertes, alertes qui m'ont été assignées, désaccords à trancher.
- **Profil actif** en haut à droite (changer de profil).

## 4. Les 6 pages + la fiche compte

### 1. Vue d'ensemble — « où en est la menace ? »
- Chiffres clés : alertes nouvelles / en revue / décidées ; comptes rattachés au MOI ; opérations actives
  (7 derniers jours).
- Activité dans le temps (posts suspects par jour et par plateforme), opérations documentées posées sur la frise.
- Dernières opérations repérées (cartes) et alertes au plus fort score.
- Fiabilité mesurée (dernier lot à l'aveugle) : ce que vaut l'outil, dit honnêtement.
- Bandeau **sources** : plateformes couvertes, volumes, fraîcheur de chaque collecte.
→ Chaque chiffre ouvre la liste filtrée ; une opération ouvre sa fiche ; une alerte ouvre la fiche compte.

### 2. Alertes — la file de tri de l'équipe
- Tableau : compte, plateforme, score, **méthodes qui l'ont trouvé** (règles, GNN, image, PageRank), signes
  principaux, opération rattachée, statut, assigné à, date.
- Onglets : **Toutes** · **À moi** · **À trancher** (désaccords) · **Activité de l'équipe** (journal : qui a
  décidé quoi, verdicts par analyste, export des étiquettes).
- Filtres : plateforme, statut, méthode, opération, signe, score. Tri sur chaque colonne.
- Actions : s'assigner, assigner (superviseur), verdict rapide, ouvrir la fiche.

### Fiche compte — le cœur de l'outil (ouverte depuis n'importe quelle page)
- **En-tête** : pseudo, plateforme, lien vers le profil réel, création, abonnés, bio, statut de l'alerte.
- **Pourquoi ce compte ?** : chaque signe = phrase claire + **preuve** (le post, le texte lu dans la vidéo,
  l'image) + **source** (rapport, page). Signes de contenu distingués des signes de comportement, chacun avec sa
  fiabilité mesurée (bots / humains vérifiés qui le déclenchent).
- **Scores par méthode** (règles, GNN, PageRank, IA simple) et rang dans chacune.
- **Chronologie** de ses posts, avec les médias.
- **Médias** : vignettes, texte lu à l'écran, voix transcrite, **même média ailleurs** (autres comptes et
  plateformes). Un média s'ouvre dans un **panneau latéral** (images clés, texte, voix, premier diffuseur).
- **Preuve visuelle** : vignette de la capture d'expert **à côté** de l'image retrouvée, avec la similarité.
- **Lecture du LLM** : qui est accusé, de quoi, quel média est imité (avec renvoi au post).
- **Voisinage** : son groupe coordonné et ses liens (mini-graphe) → ouvrir dans « Réseau ».
- **Verdict** + commentaire ; historique des avis. Exporter la fiche (PDF) ; STIX 2.1 plus tard.

### 3. Opérations — liste et fiche d'opération
- Liste : opérations documentées (Antibot4Navalny, VIGINUM) et repérées par l'outil ; date, cible ou scrutin,
  plateformes, nombre de comptes et de médias rattachés.
- Fiche : **récit et phrases-types** (occurrences dans le temps, langues), source de la documentation, frise,
  personnes visées, **médias usurpés**, comptes rattachés, médias de l'opération, graphe de l'opération,
  techniques DISARM proposées.

### 4. Réseau — exploration du graphe et des groupes coordonnés
- Graphe interactif plein écran : comptes, posts, médias, domaines ; liens typés (répond, cite, même vidéo,
  même texte, coordination dans le temps). Couleur = statut ou méthode ; taille = score.
- Liste des groupes suspects avec **pourquoi** (lien direct, même post poussé, même vidéo) et l'explication du LLM.
- Clic sur un nœud → panneau latéral résumé → fiche compte ou média.

### 5. Preuves — les médias
- Onglet **Galerie** : médias suspects, médias identiques regroupés (entre comptes et plateformes), logos de
  médias reconnus, premier diffuseur.
- Onglet **Recherche par l'image** : déposer une capture d'expert → vignettes → correspondances dans nos
  données (vignette | image retrouvée | similarité) → comptes.

### 6. Fiabilité — ce que vaut l'outil
- Onglet **Règles** : chaque règle (libellé, famille, poids, **source**, version) et sa **fiabilité mesurée** ;
  clic → les comptes qui la déclenchent (Alertes filtrées).
- Onglet **Lots à l'aveugle** : composition et résultats par famille ; clic sur un compte vérifié → sa fiche.
- Onglet **Méthodes** : comparaison (PR-AUC, humains accusés à tort), limites connues.

## 5. Parcours types

1. **Tri du matin** : Vue d'ensemble → « 12 nouvelles alertes » → Alertes filtrées → fiche compte → preuves →
  verdict → suivante.
2. **Nouvelle opération signalée** : Opérations → médias usurpés → comptes rattachés → Réseau (forment-ils un
  groupe ?) → assigner les comptes à l'équipe.
3. **Doute sur un signe** : fiche compte → clic sur le signe → Fiabilité › Règles → décider en connaissance de cause.
4. **Démo / jury** : profil Lecteur → Vue d'ensemble → une opération réelle → un compte → preuve visuelle côte à
  côte → Fiabilité.

## 6. Priorités de construction

MVP : Vue d'ensemble, Alertes (Toutes, À moi), fiche compte complète, Opérations, Réseau, Fiabilité.
Ensuite : onglets « À trancher » et « Activité », Preuves (galerie, recherche par l'image), temps réel, PDF, STIX.

## 7. Hors périmètre du prototype

Authentification réelle, droits fins, hébergement en ligne, collecte lancée depuis l'interface,
apprentissage fédéré entre organismes.
