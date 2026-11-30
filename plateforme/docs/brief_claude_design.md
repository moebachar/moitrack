# Brief de design — plateforme moitrack (v2)

## 0. Ce qui n'a pas marché la première fois (à éviter absolument)

Une première proposition a été rejetée parce qu'elle :
- faisait **« design généré par IA »** : fond sombre, effets lumineux, dégradés, ambiance « cockpit futuriste » ;
- était **surchargée** : trop de blocs, de chiffres et de graphiques sur chaque écran ;
- n'était **pas intuitive** : on ne savait pas où regarder ni quoi faire.

Ce qu'on veut à la place : un **logiciel d'entreprise moderne, clair et calme**, qu'on comprend sans formation.

## 1. Références d'ambiance (s'en inspirer, ne rien copier)

| Référence | Ce qu'on veut en retenir |
|---|---|
| **LinkedIn** | la page profil : une carte d'en-tête claire puis des sections empilées, lisibles, aérées ; c'est exactement l'esprit de notre fiche compte |
| **Sites de l'administration française** | sobriété, sérieux, lisibilité, accessibilité, confiance ; beaucoup de blanc, une couleur d'accent |
| **ClickUp, Wrike** | des listes de travail simples (une ligne = une tâche, un statut, une personne), des filtres discrets, des panneaux latéraux qui s'ouvrent au clic |

Important : **identité propre**. Ne reprends ni le nom, ni le logo, ni la charte, ni la typographie réservée
d'aucune de ces références (en particulier, aucun élément de l'identité de l'État : Marianne, bloc
« République française », police réservée).

## 2. Principes de design (dans l'ordre d'importance)

1. **Clair** : thème clair uniquement (fond blanc / gris très léger, texte foncé). Pas de mode sombre.
2. **Simple** : chaque écran a **un seul but**, et on voit tout de suite quoi faire. Une action principale par écran.
3. **Peu à la fois** : on montre l'essentiel ; le détail s'ouvre **au clic** (panneau latéral, section dépliable,
   onglet). Mieux vaut 5 informations utiles que 20 informations possibles.
4. **Sobre** : une couleur d'accent, quelques couleurs d'état (nouveau, en cours, décidé, à trancher) ; pas de
   dégradé, pas de lueur, pas d'ombre lourde, pas d'icône « étincelle IA », pas de verre dépoli.
5. **Lisible** : typographie sans empattement simple et neutre, tailles généreuses, beaucoup d'espace blanc,
   alignements rigoureux, tableaux aérés.
6. **Rassurant** : l'outil donne des **indices**, l'analyste décide. Vocabulaire mesuré (« signe », « preuve »,
   « fiabilité »), jamais « coupable » ni rouge alarmant partout.

## 3. Le produit en une phrase

**moitrack** aide une équipe d'analystes à repérer, sur X, Telegram, Bluesky et Tumblr, les comptes et les contenus
d'une campagne de désinformation étrangère déjà documentée (fausses vidéos aux couleurs de vrais médias), avec pour
chaque compte signalé **la liste des raisons, chacune avec sa preuve et sa source**.

Utilisateurs : **analystes** (trient et décident), **superviseur** (répartit le travail), **lecteur** (consulte,
ex. un partenaire ou un jury). Interface **en français**, sur ordinateur de bureau.

## 4. Les écrans (6 pages + la fiche compte) — v3

Navigation : **pas de barre latérale**. Une **barre de navigation horizontale en haut**, comme LinkedIn ou les
sites publics : logo à gauche, les 6 pages au centre (Accueil · Alertes · Opérations · Réseau · Preuves · IA),
à droite la recherche, le filtre de plateforme (Toutes / X / Telegram / Bluesky / Tumblr) et le profil. Le
contenu occupe toute la largeur sous la barre.

Pour chaque écran : **ce qu'on voit tout de suite** / **ce qui s'ouvre au clic**.

### Accueil (tableau de bord riche, mais rangé)
- Une grille de cartes régulière, chaque carte = **un message** et un type de graphique adapté :
  chiffres clés (alertes à traiter, à moi, comptes liés, opérations actives) ; courbe de l'activité par jour ;
  barres par plateforme ; anneau des statuts d'alerte ; calendrier de chaleur des publications suspectes ;
  classement des médias les plus imités ; frise des opérations récentes ; 5 dernières alertes.
- Riche ne veut pas dire chargé : beaucoup d'air entre les cartes, une seule couleur d'accent déclinée,
  titres de cartes courts, pas de légende inutile.
- Au clic : chaque carte ouvre la liste ou la page correspondante.

### Alertes (la page la plus utilisée)
- Tout de suite : une **liste de travail** façon ClickUp / Wrike, 6 colonnes au plus : compte, plateforme, raison
  principale (une phrase), statut, assigné à, date. Onglets simples : À traiter · À moi · Toutes.
- Au clic sur une ligne : la fiche compte (page ou grand panneau latéral).

### Fiche compte (le cœur : façon page profil LinkedIn)
- Carte d'en-tête : nom, pseudo, plateforme, date de création, abonnés, statut de l'alerte, bouton « Donner mon avis ».
- Section **« Pourquoi ce compte est signalé »** : 3 à 5 raisons au plus visibles, chacune en une phrase, avec
  « voir la preuve » (le post, l'image, le texte lu dans la vidéo) et la source (ex. « Rapport VIGINUM 2024, §2.1 »).
- Section **Preuve visuelle** : l'image montrée par un expert à côté de l'image retrouvée chez ce compte.
- Sections repliées par défaut : publications, médias, comptes liés, détails techniques (scores des méthodes).
- Avis de l'analyste : 4 choix simples (Bot de la campagne · Humain · Autre faux compte · Je ne sais pas) + commentaire.

### Opérations (simplifiée)
- Tout de suite : des cartes (nom, date, cible, nombre de comptes liés). Rien de plus.
- Au clic : une page courte, lisible comme un article : le récit en 3 lignes, les médias imités, les comptes liés.

### Réseau (simplifiée)
- Tout de suite : le graphe seul, épuré, avec une légende de 3 éléments au plus.
- Au clic sur un point : un petit panneau avec le compte et « ouvrir la fiche ».

### Preuves (simplifiée)
- Tout de suite : une galerie d'images, un seul filtre (plateforme).
- Au clic : l'image en grand et les comptes qui l'ont publiée.

### IA (nouvelle page)
L'IA de l'outil tourne en local (rien ne sort de la machine). La page sert à :
- **poser une question** en français sur les données (ex. « Quels comptes ont publié cette vidéo ? »,
  « Résume l'opération du 26 novembre ») ; chaque réponse **cite ses sources** (liens vers les posts et les
  fiches) ;
- **lire des synthèses prêtes** : résumé de la semaine, explication d'un groupe de comptes, récit d'une vidéo
  (qui est accusé, de quoi, quel média est imité).
- Mention discrète et constante : « Suggestion de l'IA, à vérifier ». Design sobre comme le reste : pas
  d'étincelles, pas de dégradés, pas d'avatar de robot.

La page « Fiabilité » est supprimée.

## 5. Exemples de contenus (pour des maquettes crédibles, pseudos inventés)

- Volumes : 75 369 publications analysées ; 48 947 comptes ; 33 alertes au dernier passage ; 39 opérations
  documentées en 2026.
- Exemple d'opération : « Présidentielle 2027 — équipe de campagne visée » (19–25 nov. 2026), 22 fausses vidéos aux
  couleurs de médias connus.
- Exemple de raison : « Répond à des médias en citant la vidéo d'un autre compte » — preuve : 5 réponses de ce type
  — source : rapport VIGINUM 2024, §2.1.
- Pseudos : invente-les (ex. `nadia_k8392`, `PaulDurand_77`) ; aucun vrai compte.

## 6. Contraintes techniques (pour que le design soit construit fidèlement)

React + TypeScript, Tailwind CSS, **composants shadcn/ui** (thème clair), graphiques **Apache ECharts** (sobres,
aux couleurs du design), graphe de réseau **Sigma.js**. Accessibilité : bons contrastes, aucune information
portée par la couleur seule.

## 7. Ce que j'attends

1. Le système de design en une page : couleurs (claires), typographie, espacements, composants de base (ligne de
   liste, badge de statut, badge de plateforme, carte « raison + preuve + source », panneau latéral).
2. La **fiche compte** et la page **Alertes** d'abord, puis les autres pages.
3. Un prototype navigable : Accueil → Alertes → fiche compte → donner son avis ; Accueil → IA (une question,
   une réponse sourcée).

Le test de réussite : quelqu'un qui découvre l'outil comprend en 30 secondes **ce qu'il voit et quoi faire**.
