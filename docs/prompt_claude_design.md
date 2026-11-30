Bonjour ! J'aimerais une figure qui raconte notre projet de hackathon : ce qui est déjà fait et ce qui reste prévu.
Je te laisse entièrement libre de la forme, du style et de la métaphore visuelle : sois créatif, surprends-moi.
Ma seule demande : qu'on voie au premier coup d'œil ce qui est FAIT et ce qui est PRÉVU.

## Le contexte
Hackathon « Désinformation et Souveraineté démocratique » (Grand Palais, Paris, 2–4 décembre 2026),
défi n° 1 : détecter et caractériser la menace informationnelle. Équipe CESI LINEACT.
Notre outil s'appelle **moitrack**. Il ne cherche pas « la désinformation » en général : il suit un
**mode opératoire russe déjà documenté, « Matriochka »**. Ce mode opératoire publie de fausses vidéos aux
couleurs de vrais médias (BFM, Le Monde, France 24…) et tague journalistes et fact-checkers pour les pousser à
réagir. En novembre 2026, il vise l'équipe de campagne présidentielle de Raphaël Glucksmann. L'outil rattache
des comptes à ce mode opératoire et explique chaque alerte (« pourquoi ce compte est suspect », avec la source).
Ce sont des indices : c'est l'analyste humain qui décide.

## Le fil du projet (4 grandes étapes)
1. **Collecter** des données réelles. Le mentor de VIGINUM refuse les données inventées.
2. **Structurer** ces données en graphe : qui répond à qui, qui cite qui, qui tague qui.
3. **Analyser** avec des règles d'analyste, la lecture des vidéos et une IA sur le graphe.
4. **Outil en temps réel** pour l'analyste.

## ✅ Déjà fait
- 20 règles d'analyste tirées des rapports de VIGINUM, chacune avec sa source (« compte créé juste avant
  l'opération », « répond à 5 médias en quelques minutes »…).
- Collecte réelle sur X (et code prêt pour Bluesky).
- Vérité terrain officielle : les 16 comptes de Matriochka publiés par VIGINUM. 5 sont encore en ligne, et
  leurs vrais posts de 2024 ont été récupérés.
- Collecte « boule de neige » : on part des bots connus et on tire le fil. Elle a trouvé toute seule un 2e bot
  de la campagne de novembre 2026.
- Nouveaux signes, découverts sur ces vrais cas :
  - « réveil brutal » : un vieux compte piraté, muet depuis des mois, qui se met à publier dans une autre
    langue ;
  - « demande à Grok de vérifier » : le vieux « c'est vrai ? » adressé à l'IA de X ;
  - vues gonflées : 141 000 vues pour 152 abonnés.
- Lecture du texte caché DANS les vidéos (OCR) : l'outil retrouve la phrase-type de la campagne, « cette
  affaire nuit à la réputation de Raphaël Glucksmann, car X fait partie de son équipe », et le logo du média
  imité. Il repère aussi la même vidéo publiée par plusieurs comptes.
- Graphe interactif des comptes, avec détection des groupes de comptes suspects reliés entre eux.
- Premier prototype d'IA sur le graphe : un compte entouré de comptes suspects devient lui-même suspect.
  Test clé : retrouve-t-elle les bots même quand on lui cache les signes de profil (cas des comptes piratés) ?
- Rapport HTML pour l'analyste : chaque alerte est expliquée, avec sa preuve et sa source.

## 🔜 Prévu
- Relance automatique de la collecte pour suivre la campagne en temps réel, avec un tableau de bord.
- Frise temporelle des posts suspects, et résumé automatique de chaque groupe suspect par une IA locale
  (rien ne sort de la machine : souveraineté).
- Étiquettes vérifiées par l'analyste, pour mieux entraîner et évaluer l'IA.
- IA sur graphe plus avancée (réseau de neurones sur graphe).
- Plus tard : apprentissage fédéré entre organismes, qui ne peuvent pas partager leurs données.
- Autres plateformes (Tumblr, Bluesky) et autres modes opératoires (Storm-1516 : 300 sites déjà listés par
  VIGINUM).

## Pour la figure
- Elle servira dans notre présentation de finale (projetée sur grand écran) : elle doit rester lisible de loin.
- En français.
- Tu peux regrouper, simplifier ou reformuler les éléments ci-dessus comme tu le juges bon. N'invente pas de
  chiffres qui ne sont pas dans ce message.
- Si plusieurs idées te viennent, propose-m'en 2 ou 3 très différentes.
