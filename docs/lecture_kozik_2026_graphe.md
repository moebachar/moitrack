# Fiche de lecture — Kozik, Pawlicki, Choraś (2026), « Countering Disinformation Campaigns and Narratives: An Innovative Graph-Based Solution… »

3D-Sec '26 (ACM), 15–19 nov. 2026, La Haye — 9 pages — DOI 10.1145/3843205.3845624 — fichier : `docs/3843205.3845624.pdf`.

## Ce qu'ils font
- Outil pour analystes (agences, ministères) : regroupe des **documents** (articles, messages) en thèmes grâce à
  des plongements de phrases (Sentence-BERT), les affiche en **graphe de contenus**, suit les thèmes dans le temps,
  mesure le ton (négatif / positif), et résume avec un LLM local (Bielik, via Ollama).
- Vues : histogramme des documents par jour, statistiques des sources, graphe thématique, historique des
  récits, chronologie d'un thème, recherche de « groupes suspects » (= groupes au ton très négatif, en rouge).
- Architecture : microservices Docker, **installé sur place** (pas de cloud) → contrôle des données.
- Cas réel : crise migratoire à la frontière Pologne–Biélorussie (2021–2024), textes de presse seulement.

## Ce qu'il vaut pour nous
- **Bon article, sérieux, récent et proche de notre sujet**, mais c'est un article « système » : **aucune mesure
  chiffrée** (ni précision, ni rappel, ni comparaison quantitative). À citer comme travail voisin, pas comme preuve.
- **Différence clé avec moitrack** : leur graphe relie des CONTENUS (de quoi on parle) ; le nôtre relie des
  COMPTES (qui agit avec qui) et rattache chaque compte à un mode opératoire documenté, avec une explication et
  une évaluation sur des comptes étiquetés par VIGINUM / un expert. Ils disent eux-mêmes ne pas cartographier
  les communautés (« it does not monitor communities »). Les deux approches sont complémentaires.
- Leur « groupe suspect » = ton négatif : critère faible pour un MOI (un vrai débat peut être négatif).

## Idées à reprendre
1. **Frise temporelle** des posts suspects par jour (vue simple, très parlante en démo).
2. **Résumé automatique d'un groupe suspect** par un LLM local (souveraineté : rien ne sort de la machine).
3. **Tableau comparatif** avec les outils existants (GDELT, Graphika, Dataminr…) pour notre présentation.
4. Lire leur référence [8] : Kątek et al. 2025, *Neurocomputing* 654, 131327 — **réseaux de neurones sur graphe
   contre les fausses informations**, utile pour notre étape « IA sur le graphe ».
