# Brief de design — plateforme moitrack

Tu as **une liberté totale sur le design**. Ce document dit ce que la plateforme doit permettre et ce qu'elle
contient ; à toi de décider à quoi elle ressemble. Objectif : une plateforme qui a le niveau de finition d'un
produit professionnel déjà sur le marché — celui qu'utiliserait une agence publique de lutte contre les ingérences
numériques étrangères ou une grande équipe de renseignement sur les menaces. **Identité visuelle propre** : ne
reprends le nom, le logo ni la charte d'aucune entreprise existante.

## 1. Le produit en une phrase

**moitrack** aide une équipe d'analystes à repérer et à caractériser, sur X, Telegram, Bluesky et Tumblr, les
comptes, les contenus et les réseaux d'un **mode opératoire informationnel connu** — une campagne étrangère
documentée, par exemple « Matriochka », qui fabrique de fausses vidéos aux couleurs de vrais médias pour accuser
des personnalités — avec, pour chaque alerte, **une explication et sa source**.

Principe qui doit se voir partout : **l'outil donne des indices expliqués, l'analyste décide**. Jamais de
« coupable » affiché : on parle de « signes », de « preuves », de « fiabilité mesurée », de « verdict de l'analyste ».

## 2. Pour qui

- **Analyste** : passe ses journées dans l'outil ; trie des alertes, lit des preuves, donne un verdict.
  Utilisateur expert, qui veut de la densité d'information, de la vitesse et de la précision.
- **Superviseur** : répartit le travail, tranche les désaccords entre analystes, suit l'activité.
- **Lecteur** : partenaire, jury, décideur ; consulte sans modifier. Doit comprendre en 2 minutes.

Contexte d'usage : écran de bureau large (conçois pour 1440 px de large et plus), sessions longues, langue
**française** (toute l'interface, y compris les dates « 26 nov. 2026 » et les nombres « 48 947 »).

## 3. Vocabulaire de l'outil (à rendre visuellement cohérent)

- **Alerte** : un compte que l'outil propose d'examiner. Statut : `Nouvelle` → `En revue` (assignée) →
  `Décidée` → `Close` ; ou `Contestée` (deux analystes en désaccord).
- **Verdict** de l'analyste : `Bot de l'opération` · `Humain` · `Autre faux compte` · `Indécidable`.
- **Signe** : une règle déclenchée par le compte. Deux familles à distinguer visuellement :
  - signes de **contenu** (ex. « reprend la phrase-type d'une opération », « même vidéo que d'autres comptes ») ;
  - signes de **comportement / profil** (ex. « compte sans bio », « répond en rafale »), moins fiables.
  Chaque signe a une **preuve** (un post, un texte lu dans une vidéo, une image) et une **source** (un rapport et
  sa page, ex. « VIGINUM 2024 §2.1 »).
- **Fiabilité mesurée** d'un signe : combien de bots confirmés et combien d'humains vérifiés le déclenchent
  (ex. « 2 bots / 10 · 0 humain / 58 »). C'est ce qui rend l'outil honnête : à montrer à côté des signes.
- **Méthodes** qui trouvent un compte : `Règles`, `GNN` (réseau de neurones sur graphe), `Image` (recherche par
  l'image), `PageRank`. Un compte peut être trouvé par plusieurs méthodes : à montrer d'un coup d'œil.
- **Score** (0 à 1) et **rang** dans chaque méthode.
- **Opération** : une vague documentée de la campagne (date, cible, récit, médias usurpés).
- **Groupe coordonné** : des comptes liés (se répondent, poussent le même post, publient la même vidéo).
- **Média usurpé** : le vrai média dont la fausse vidéo copie l'habillage (BFM, Le Monde, France 24, Euronews…).
- **Plateformes** : X, Telegram, Bluesky, Tumblr — un repère visuel discret et constant pour chacune.

## 4. Structure : 6 pages + une fiche compte

Barre latérale : Vue d'ensemble · Alertes · Opérations · Réseau · Preuves · Fiabilité.
Partout : **filtre de plateforme** global, **recherche globale** (pseudo, lien de post, opération, personne visée),
**fraîcheur des données** (dernier passage d'analyse, dernière collecte), **notifications**, **profil actif**
(au prototype : choix du profil à l'ouverture, sans mot de passe).

### 4.1 Vue d'ensemble — « où en est la menace ? »
Chiffres clés (alertes nouvelles / en revue / décidées, comptes rattachés, opérations actives sur 7 jours) ;
activité dans le temps par plateforme avec les opérations posées sur la frise ; dernières opérations (cartes) ;
alertes au plus fort score ; encart « fiabilité mesurée » ; bandeau des sources (plateformes, volumes, fraîcheur).
Chaque chiffre est cliquable vers la liste correspondante.

### 4.2 Alertes — la file de tri de l'équipe
Tableau dense : compte, plateforme, score, méthodes, signes principaux, opération, statut, assigné à, date.
Onglets : Toutes · À moi · À trancher · Activité de l'équipe. Filtres et tri sur chaque colonne ; actions rapides
(s'assigner, assigner, verdict rapide). Pense au tri de dizaines d'alertes par jour, au clavier si possible.

### 4.3 Fiche compte — le cœur du produit (à soigner en priorité)
- En-tête : pseudo, plateforme, lien vers le profil réel, date de création, abonnés, bio, statut, assigné à.
- **« Pourquoi ce compte ? »** : la liste des signes, chacun = une phrase claire + sa preuve + sa source + sa
  fiabilité mesurée ; contenu et comportement séparés.
- Scores et rangs par méthode.
- Chronologie des posts du compte, avec leurs médias.
- Médias : vignettes, **texte lu à l'écran** (OCR), **voix transcrite**, « ce même média publié ailleurs » (autres
  comptes, autres plateformes). Un média s'ouvre dans un panneau latéral (images clés de la vidéo, texte, voix,
  premier diffuseur).
- **Preuve visuelle côte à côte** : la vignette tirée de la capture d'un expert, à côté de l'image retrouvée
  dans nos données, avec la similarité (ex. 0,84).
- Lecture par l'IA locale : qui est accusé, de quoi, quel média est imité, avec renvoi au post.
- Voisinage : mini-graphe du groupe coordonné, bouton « ouvrir dans Réseau ».
- **Verdict** : 4 choix + commentaire ; historique des avis (qui, quand, quoi). Export PDF.

### 4.4 Opérations — liste et fiche
Liste (date, cible ou scrutin, plateformes, comptes et médias rattachés, source de la documentation).
Fiche : récit et phrases-types (occurrences dans le temps, langues), frise, personnes visées, **médias usurpés**,
comptes rattachés, médias, graphe de l'opération, techniques du référentiel DISARM.

### 4.5 Réseau — exploration plein écran
Graphe interactif (comptes, posts, médias, domaines ; liens typés : répond, cite, même vidéo, même texte,
coordination dans le temps). Couleur = statut ou méthode, taille = score. Liste des groupes avec leur
« pourquoi ». Clic sur un nœud → panneau latéral → fiche.

### 4.6 Preuves — les médias
Onglet Galerie (médias suspects, médias identiques regroupés entre comptes et plateformes, logos reconnus).
Onglet Recherche par l'image (déposer une capture d'expert → vignettes → correspondances → comptes).

### 4.7 Fiabilité — ce que vaut l'outil
Onglet Règles (libellé, famille, poids, source, fiabilité mesurée) · Onglet Lots à l'aveugle (vérifications
humaines sur des comptes jamais vus, résultats par famille) · Onglet Méthodes (comparaison, limites connues).
Ton : transparent, presque scientifique ; c'est ce qui donne confiance.

## 5. Ordres de grandeur réels (pour des maquettes crédibles)

- 75 369 posts analysés (X 67 381, Telegram 7 958, Bluesky 30, Tumblr 0) ; 48 947 comptes ; 25 279 médias.
- 33 alertes dans le dernier passage ; 348 comptes retenus pour examen ; 22 règles dans la signature.
- 39 opérations documentées en 2026 (ex. « Présidentielle 2027 : équipe de campagne visée, 19–25 nov. »,
  « USAID et élections européennes, 26 nov. », « Fusillade de Cracovie (Tumblr), 10 nov. »).
- Comparaison des méthodes (qualité de classement, 1 = parfait) : GNN 0,93 · PageRank 0,71 · Règles 0,46 ·
  hasard 0,15 ; humains vérifiés dans les 100 premiers : GNN 1 · Règles 29.
- Exemple de signe : « Répond à une cible en citant le post d'un autre compte » — preuve « 5 réponses citant le
  post d'un autre compte » — source « VIGINUM 2024 §2.1 » — fiabilité « 2 bots / 10 · 23 humains / 58 ».
- Pseudos pour tes maquettes : **invente-les** (ex. `nadia_k8392`, `PaulDurand_77`, `infos_libres_fr`) ; n'utilise
  aucun pseudo réel de personne.

## 6. Contraintes de réalisation (pour que ton design soit construit fidèlement)

- Code cible : **React + TypeScript, Tailwind CSS, composants shadcn/ui** ; graphiques **Apache ECharts**
  (habillés aux couleurs de ton système de design) ; graphe de réseau **Sigma.js** (WebGL). Si tu livres du code, reste dans cet univers.
- Densité d'information élevée mais lisible ; états à prévoir : chargement, vide, erreur, « aucune preuve ».
- Accessibilité : contrastes suffisants, l'information ne passe jamais par la seule couleur (statuts, plateformes).
- Clair et/ou sombre : à toi de choisir ; si tu fais les deux, dis lequel est l'expérience principale.

## 7. Ce que j'attends de toi

1. Une **identité** (nom moitrack, logo ou logotype, ton) et un **système de design** : couleurs, typographie,
   espacements, composants (tableau, badge de statut, badge de plateforme, carte de signe avec preuve et source,
   jauge de fiabilité, panneau latéral, frise, graphe).
2. Les **maquettes des 6 pages et de la fiche compte**, la fiche compte en premier et dans le détail.
3. Les états clés (alerte nouvelle, contestée, décidée ; écran de choix du profil ; vue Lecteur).
4. Si possible, un **prototype navigable** reliant les pages selon les parcours :
   tri du matin (Vue d'ensemble → Alertes → fiche → verdict) ; opération signalée (Opérations → comptes →
   Réseau) ; démo (Vue d'ensemble → opération → compte → preuve visuelle → Fiabilité).

Surprends-moi : sérieux, précis, beau.
