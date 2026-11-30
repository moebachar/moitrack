# Premiers cas réels — campagne Matriochka contre l'équipe Glucksmann (collecte X du 26 nov. 2026)

Ce sont des indices, pas des verdicts. Les accusations montrées dans les vidéos sont FAUSSES
(fabriquées par la campagne) : ne pas les reprendre.

## 1. Post de bot désigné par un expert

- Post : https://x.com/AbdoPeace9/status/2125609502477340686 (25 nov. 2026, 15:16 UTC)
- Désigné par Antibot4Navalny comme « part of Kremlin-aligned 3+-day operation smearing Raphaël
  Glucksmann's presidential campaign staff » : https://x.com/antibot4navalny/status/2125699572886290584
- Ce qu'on observe (données X collectées) :
  - vidéo aux couleurs d'un média, fausse accusation contre un membre de l'équipe (Jérôme Guedj) ;
  - texte en anglais, tague 10 comptes : la personne visée + médias (AFP, France 24, Euronews, Reuters,
    Politico Europe, The Sun, laSexta, The Objective, Público) ;
  - compte créé en 2019, sans bio, 152 abonnés ; ses anciens posts : politique égyptienne en arabe (2019),
    spam crypto (juin) → **compte ancien réveillé brutalement, sujet et langue différents : compte
    probablement piraté ou revendu** (évolution 2026 notée par Antibot4Navalny) ;
  - 141 423 vues, alors qu'Antibot4Navalny note que la portée organique de ces vidéos est
    « typiquement sous 1K vues » (https://x.com/antibot4navalny/status/2125358506924773846)
    → vues probablement gonflées.
- Seule réponse : @AlerteDebunk (créé le 25 nov. 2026, le jour même ; 0 abonné ; 146 posts),
  qui demande à **@Grok** de vérifier l'affirmation → variante 2026 de la règle « demande de vérification ».
  À vérifier par l'analyste.

## 2. Le message type (lu dans les captures d'Antibot4Navalny)

Captures : https://x.com/antibot4navalny/status/2124975116513882505 (23 nov.) et
https://x.com/antibot4navalny/status/2125693928540356683 (25 nov.). Images dans `data/antibot4navalny/`.

- Phrase répétée dans les vidéos (19 sur 22 vidéos en 2 jours selon Antibot4Navalny) :
  « Cette affaire nuit à / jette le discrédit sur la réputation de Raphaël Glucksmann, car / puisque
  <personne> fait partie de son équipe (de campagne) » ; versions anglaises : « This scandal is having a
  negative impact on Raphaël Glucksmann's reputation… ».
- Médias imités (logos dans les vidéos) : BFM, CNews, Financial Times, France 24, Le Monde, RFI, TF1 Info,
  TV5 Monde, Le Parisien, 20 Minutes, Le Figaro, Les Échos, Libération, Mediapart, BBC.
- Fausses unes datées du 24 nov. 2026 : Le Figaro, Le Parisien, La Croix, Libération.
- Personnes visées (vues dans les captures) : Aurélien Rousseau (@aur_rousseau, premier visé le 19 nov.),
  Simon Bernard, David Assouline, Pierre Jouvet, Rémi Cardon, Zoé Reyners, Sébastien Vincini, Alexis Braud,
  Lamia El Aaraje, David Colon, Temanuata Girard, Guillaume Garot, Johanna Rolland, Carole Delga,
  Pascaline Lécorché, Michaël Delafosse, Jérôme Auslender, Patrick Mennucci, Luc Broussy, Boris Vallaud,
  Frédéric Massot, Laurence Rossignol, Nicolas Mayer-Rossignol, Thomas Pellerin-Carlin,
  Marie-Pierre de La Gontrie, Emmanuel Maurel, Aurore Lalucq, Nora Mebarek, Arthur Delaporte,
  Jérôme Guedj (post réel ci-dessus).

## 3. Leçon pour la collecte

La recherche X par mots-clés (« Glucksmann » + vidéo, 19–26 nov. : 339 posts, 196 comptes) **n'a pas
retrouvé le post du bot**, alors que « from:AbdoPeace9 » le retrouve. La recherche par mots-clés semble
écarter ces comptes (hypothèse probable, non confirmée). Il faut donc partir des posts de bots connus
et des comptes tagués (médias, personnes visées), pas seulement des mots-clés.

Fichiers bruts : `data/antibot4navalny_19-24nov.jsonl`, `data/antibot4navalny/posts_cites_par_antibot.jsonl`,
`data/raw_x_videos_glucksmann.jsonl`.

## 4. Les 16 comptes X de Matriochka listés par VIGINUM (STIX, juin 2024) — état au 26 nov. 2026

Source : https://github.com/VIGINUM-FR/Rapports-Techniques (bundle STIX Matriochka), copié dans
`data/externe/viginum_rapports_techniques/`. Liste : `verite_terrain/viginum_matriochka_comptes_x.csv` ;
organisations visées : `verite_terrain/viginum_matriochka_cibles.csv`.

- 11 comptes introuvables (supprimés ou suspendus) ; 5 encore en ligne, muets depuis févr.–mars 2024.
  Leurs derniers posts : `data/raw_x_viginum_matriochka_2024.jsonl`.
- Même schéma « réveil brutal » qu'en 2026 :
  - KabilashChoudh1 : posts en hindi sur des sujets indiens (juin 2020), silence, puis en févr. 2024
    un post en anglais contre Zelensky ;
  - sumanadevi97142, MalaVik96720930 : simples reposts de grands comptes (MrBeast, Cobratate) en nov. 2023,
    puis posts pro-Kremlin en anglais en 2024 (compte « chauffé » avant usage).
  → Signe programmable : changement brutal de langue / de sujet après une longue inactivité.
    Il tient même quand le compte est ancien (là où « compte récent » échoue).

## 5. Même vidéo publiée par deux comptes VIGINUM (trouvé par l'outil, 26 nov. 2026)

`moitrack/video.py` (empreintes visuelles, distance 0 sur les 5 images comparées) montre que
**GonsalvesI76113** et **sumanadevi97142** (tous deux listés par VIGINUM, Matriochka 2024) ont publié la
**même vidéo** (« BANQUE DE FRANCE ! ARRÊTE DE MENTIR… », lue par OCR) le 7 févr. 2024, à 6 minutes
d'intervalle, avec deux textes différents :
- https://x.com/i/status/1755282687651111198 (sumanadevi97142, 17:29 UTC) : « A French far-right union has released a video… »
- https://x.com/i/status/1755284125668311431 (GonsalvesI76113, 17:35 UTC) : « Bank of France! Stop lying!… »
→ Conforme au schéma VIGINUM 2024 (§2.1) : plusieurs semeurs publient le même faux contenu.
Contre-exemple à garder en tête : deux internautes ordinaires partageant la même capture d'une polémique
déclenchent aussi « meme_video » (cas NanouneK / goodgone06) : c'est un indice, l'analyste tranche.

## 6. Deux comptes VIGINUM sous le même post d'un compte d'actualité (trouvé par l'outil, 26 nov. 2026)

Groupe suspect n° 4 de `sortie_x/groupes.csv` : **sumanadevi97142** et **KabilashChoudh1** répondent au même
post de @LeFildInfo (https://x.com/i/status/1712780249442763222, 13 oct. 2023) :
- sumanadevi97142, 4 déc. 2023 : « I see this kind of news every day. The official channels are silent, what should I believe? »
- KabilashChoudh1, 17 janv. 2024 : vidéo « Banque de France » (même récit que la vidéo du §5) en taguant @banquedefrance.
Six semaines d'écart : lien de campagne (même cible, même récit), pas une action synchronisée.

## 7. Vérification à l'aveugle, lot 1 (27 nov. 2026, vérification assistée par Claude web)

Méthode : 26 comptes en alerte + 1 candidat + 15 comptes témoins tirés au hasard (graine 20261127), mélangés ;
le vérificateur ne savait pas lesquels étaient en alerte. Clé : `verification_lot1_cle.csv` ; réponses :
`verification_lot1_reponses.csv` ; étiquettes : `labels_analyste.csv` (bot_moi → 1, humain → 0).
À RELIRE par un analyste humain : ce sont des verdicts assistés, avec preuve et lien pour chacun.

| Groupe | n | bot_moi | suspect_autre | humain | inconnu |
|---|---|---|---|---|---|
| En alerte | 26 | 3 | 3 | 16 | 4 |
| Témoins | 15 | 0 | 0 | 15 | 0 |
| Candidat (ChangdarChayan) | 1 | 1 | | | |

- Nouveaux bots confirmés : **ZelmaMarilse** (réveil brutal, répond sous un post qui accuse l'équipe Glucksmann),
  **Niteesh445** (vidéos aux couleurs d'Euronews/DW sur la fusillade de Cracovie, 9 nov. 2026 = opération déjà
  listée dans `antibot4navalny_operations_2026.csv`), **ChangdarChayan** (même texte « Le gouvernement allemand…
  Wikipédia » qu'AVNEESH94972824, confirmé lui aussi).
- Évaluation (règles, 41 comptes étiquetés : 10 bots, 31 humains) : précision 0,30, rappel 0,70.
- Quels signes trompent (descriptif, 4 bots seulement) : les signes 2026 tirés de cas réels (vues_anormales,
  reveil_brutal, recit_connu, amplifie_un_signale) ne touchent AUCUN des 31 humains ; les signes 2024 (cite_un_semeur,
  semeur_media, texte_court, multi_cibles, sans_bio, sans_abonnes, tague_des_cibles) touchent autant les humains
  (militants très engagés) que les bots. NE PAS régler les poids sur ce lot : tester une signature révisée
  sur un nouveau lot à l'aveugle.

## 8. Vérification à l'aveugle, lot 2 (28 nov. 2026) : la v2 NE GÉNÉRALISE PAS

Méthode : 32 comptes jamais vérifiés (7 alertes v2, 5 alertes v1 retirées par la v2, 10 premiers de l'IA
sans signes de profil, 10 témoins), mélangés ; données = 2 boules de neige + collecte fraîche autour des
21 cibles (24–28 nov.). Clé : `verification_lot2_cle.csv` ; réponses : `verification_lot2_reponses.csv`.

| Famille | n | bot_moi | suspect_autre | humain | inconnu |
|---|---|---|---|---|---|
| Alertes v2 | 7 | 0 | 0 | 7 | 0 |
| v1 seulement | 5 | 0 | 0 | 4 | 1 |
| Top IA | 10 | 0 | 0 | 10 | 0 |
| Témoins | 10 | 0 | 3 | 6 | 1 |

- Le « 75 % de précision » de la v2 mesuré sur le lot 1 ne tient pas sur des comptes neufs (0/7).
- Signes dits « forts » trouvés chez des humains vérifiés : tague_en_masse 6, vues_anormales 5,
  amplifie_un_signale 4, meme_video 1, reveil_brutal 1 (antibot4navalny). AUCUN humain avec recit_connu ni
  video_aux_couleurs_d_un_media (signes de CONTENU), sur les 2 lots.
- Conclusion : sur X en 2026, les signes de COMPORTEMENT (profil, tags, vues, réponses, rythme) sont partagés
  par de vrais militants ; seuls les signes de CONTENU propres à la campagne (phrase-type, logo de média
  usurpé, même texte / même vidéo chez plusieurs comptes) séparent les bots. Les 7 bots confirmés en 2026
  ont tous été trouvés en partant de graines (expert, VIGINUM), pas par balayage autour des cibles.
- Étiquettes : 62 au total dans `labels_analyste.csv` (4 bots, 58 humains) + 6 comptes étiquetés à la collecte.
