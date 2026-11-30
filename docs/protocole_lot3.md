# Protocole du lot 3 (vérification à l'aveugle) — FIGÉ le 30 nov. 2026, avant tout calcul de candidats

But : mesurer honnêtement, sur des comptes JAMAIS vus, si les nouvelles méthodes (signature v3, GNN, recherche
par l'image) trouvent des bots Matriochka mieux que le hasard, et combien d'humains elles accusent à tort.
Ce document est écrit AVANT de calculer les candidats : rien ci-dessous ne sera ajusté après coup. Tout écart
sera écrit dans la section « Écarts » avec sa raison.

## Méthodes gelées

Le passage qui sert au lot 3 est lancé une seule fois, puis plus rien n'est modifié avant le dépouillement :
- signature `signatures/matriochka_v3.yaml` (état du dépôt au moment du passage, commit noté) ;
- GNN réentraîné sur le graphe hétérogène de TOUTES les données X (boules 1–3, cibles, experts), étiquettes
  = `verite_terrain/labels_analyste.csv` + comptes étiquetés à la collecte ;
- recherche par l'image : captures d'experts de `verite_terrain/references_visuelles/`, seuil cosinus fixé
  AVANT le tirage sur l'index complet (étalonnage sur la mosaïque du 25 nov. uniquement, qui est exclue des
  familles car ses comptes sont déjà étiquetés).
Le taux de contenu lu (OCR, voix) au moment du gel est noté : il fait partie des conditions du test.

## Population

Comptes X présents dans les données, SAUF : déjà étiquetés ou vérifiés (lots 1–2, `labels_analyste.csv`,
VIGINUM), graines de la boule de neige, comptes experts, comptes cibles (médias, personnalités, fact-checkers),
comptes de plus de 20 000 abonnés, comptes avec moins de 3 posts collectés (trop peu pour juger).

## Familles (10 comptes chacune, tirées dans la population)

| Famille | Règle de tirage |
|---|---|
| `v3_alerte` | comptes en alerte avec la signature v3, par score décroissant |
| `gnn_top` | comptes les mieux classés par le GNN (score hors pli), par rang |
| `image` | comptes ayant publié un média qui correspond à une vignette d'une capture d'expert (cos ≥ seuil), par cosinus décroissant ; si moins de 10, la famille est plus petite (pas de complément) |
| `controle` | tirage AU HASARD (graine 2026) dans toute la population |

Un compte présent dans plusieurs familles est gardé dans la première (ordre du tableau) et compté pour les
autres familles dans l'analyse. Le lot est mélangé (graine 2026) ; la clé reste hors de vue du vérificateur.

## Vérification

Même consigne que les lots 1–2 (`moitrack/verification.py`, Claude web dans le navigateur, observation
seule), parties de 20 comptes, verdicts : bot_moi, suspect_autre, humain, inconnu, introuvable.
Le vérificateur ne connaît ni les familles ni les scores.

## Mesures (calculées par famille, intervalle de Wilson à 95 %)

1. Précision = bot_moi / (bot_moi + humain).
2. Humains accusés à tort = humain / n.
3. Comparaison au contrôle : une méthode n'est déclarée utile que si sa borne BASSE de précision dépasse la
   borne HAUTE du contrôle. Avec n = 10, seul un écart net sera concluant : c'est assumé et sera dit tel quel.
4. Recoupement : pour chaque bot confirmé, quelles familles l'avaient trouvé.

## Préparation avant le gel (consignée par transparence)

- 30 nov. : répétition du pipeline sur toutes les données (`sorties/repetition_v3`) pour vérifier qu'il
  tourne ; seules les mesures sur les comptes DÉJÀ étiquetés ont été regardées, aucun candidat. Constat :
  `video_aux_couleurs_d_un_media` touche 9 humains vérifiés sur 58 → signature **v3.1** : ce signe et
  `tague_des_medias` ne déclenchent plus d'alerte seuls ; `recit_connu` reconnaît les phrases de l'opération
  USAID du 26 nov. (lues dans la capture d'expert). C'est cette v3.1 qui est gelée.
- Ce réglage utilise les humains des lots 1–2 : ses chiffres sur ces comptes sont donc optimistes ; seul le
  lot 3 (comptes neufs) dira s'il tient.
- 30 nov., 19 h 30 : seuil de la recherche par l'image FIXÉ à **0,72** sur l'index complet (331 700 images
  clés), mosaïque du 25 nov. seulement : vraies correspondances 0,842 et 0,775 (vérifiées à l'œil), meilleure
  fausse 0,672 ; seuil = milieu de l'écart. Aucune recherche n'a été lancée sur les autres captures avant le gel.

## Écarts

(vide au moment du gel)
