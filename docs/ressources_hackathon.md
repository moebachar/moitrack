# Ressources du Hackathon « Désinformation et Souveraineté démocratique » — Challenge 1

> Relevé fait le 26/11/2026 avec le navigateur (Chrome), l'API data.gouv et l'API tabulaire data.gouv.
> Règle : tout ce que je n'ai pas pu ouvrir est marqué **non vérifié**.
> Les 4 usages notés pour chaque ressource : **①** collecter des données · **②** graphe de comptes · **③** analyse / IA · **④** outil temps réel.
> Échelle : ✅ utile · ➖ indirect (contexte) · ❌ inutile.

---

## 0. À retenir en 5 lignes

1. **Aucune ressource officielle ne fournit de données de comptes ou de posts de réseaux sociaux.** Le graphe de comptes devra venir de notre propre collecte (Bluesky, X via outils tiers).
2. La seule source « comptes réels d'un MOI » : les **bundles STIX de VIGINUM** sur GitHub (ex. 16 comptes X de Matriochka, 352 domaines RRN).
3. Les jeux Arcom (sondages) et OME (climat TV/radio) sont du **contexte / perception**, pas des traces de diffusion.
4. Les 13 jeux Arcep sur data.gouv concernent les **télécoms** (réseaux, numéros, IPv6) : quasi inutiles pour le Challenge 1.
5. **Les critères de notation de la finale ne sont pas publiés** (le règlement dit « communiqués prochainement »).

---

## 1. Page du challenge, règles, dates

| Élément | Contenu relevé | Statut |
|---|---|---|
| Page officielle | https://hackathons-artefactadoptai.agorize.com/fr/challenges/hackathon-desinformation-souverainete-democratique1 | ouvert |
| Organisateurs | Initiative de la Présidence de la République ; organisé par Artefact / Adopt AI | ouvert |
| Lieu | Grand Palais, 10 av. des Champs-Élysées, Paris | ouvert |
| Dates finale | mer. 2 déc. 13h–18h30 · jeu. 3 déc. 9h–18h30 · ven. 4 déc. 9h–18h (lieu ouvert la nuit). Présence sur place obligatoire | ouvert |
| Calendrier | Inscriptions sept. 2026 → sélection oct. → mentorat nov. → finale 2–4 déc. | ouvert |
| Dotation | 12 000 € = 3 000 € par challenge (4 challenges) | ouvert |
| Taille | 300+ participants, 30+ équipes, 4 à 8 personnes / équipe | ouvert |
| Brief Challenge 1 | « Comment identifier en amont un contenu ou une campagne suspecte, caractériser son origine et modéliser sa propagation ? » | ouvert |
| Exemples de projets cités | détecteur temps réel de deepfakes audio/vidéo avec score de fiabilité · graphes de diffusion pour repérer les super-spreaders · outil NLP de caractérisation des manœuvres coordonnées (diffusion > reprise > amplification > légitimation) · score de « coordination inauthentique » à partir de signaux comportementaux transverses aux plateformes | ouvert |

### Règlement (page /agreements)

| Point | Contenu | Statut |
|---|---|---|
| Phase 1 (candidature) | Dépôt 15/09 → 11/10/2026 : PDF des CV + paragraphe de présentation + note d'intention (2 pages max). Jusqu'à 40 dossiers retenus | ouvert |
| Vote phase 1 | 12 → 16/10/2026, résultats avant le 20/10. 3 critères notés de 1 à 3 : pertinence des profils, du dossier, de l'approche | ouvert |
| Livrables finale | Présentation orale + support de présentation + « répertoire technique » + selon le défi : démo, vidéo ou performance en direct, déposés dans un Drive dédié | ouvert |
| Formats acceptés | doc, docx, pdf, ppt, pptx, key, odt, mp3, mpeg, mov, mp4 · en français ou en anglais | ouvert |
| Critères de notation de la finale | « définis pour chaque défi, communiqués prochainement » → **non publiés / non vérifié** | ouvert (absent) |
| Données autorisées | Aucune liste explicite trouvée. Les participants sont responsables des licences des outils utilisés ; section 14 = RGPD | ouvert |
| Propriété intellectuelle | Section présente, **contenu non résumé (non vérifié)** | ouvert, non lu en détail |

### FAQ (page /pages/faq)
- Inscription gratuite, repas offerts, transport à la charge des participants.
- Une seule équipe par personne ; candidature possible en anglais.
- **Il est permis de commencer à travailler avant le hackathon.**

### Contacts
- Organisation : hackathon-adoptai@artefact.com
- Sponsoring : estebann.alegre@artefact.com
- Pages Agorize **Sponsors** (/pages/sponsors-2) et **Équipes** (/teams) : **non vérifié** (pas ouvertes ; compte Agorize non connecté dans le navigateur).

---

## 2. Mentors (PDF du 04/11/2026, 31 mentors)

Contact par email (adresses dans le PDF) ; liste aussi sur Discord ; mentorat ouvert dès le 2 novembre.

| Organisation | Mentors |
|---|---|
| VIGINUM (Tech-Ops) | **Paul-Antoine Chevalier** (notre mentor — point fait le 10/11) |
| SGDSN – Académie de la LMI | Elsie Russier |
| Agoratlas | Clément Hammel-Cazenave |
| Storyzy | Raphaël Legoupil, Neguin Navidi |
| CNIL | Marie Duboys Fresney, Chloé Rousset, Romain Pialat (LINC) |
| Arcom | Julie Demaline |
| Arcep | Alexandre Li |
| DGA Campus OSINT | Ludovic Huth |
| Ministère de l'Europe et des Affaires étrangères | Marianne Robin, Abir Abu-Al-Ghanam, Paul Coudouy, Arthur Escaffre-Fauré |
| Ministère des Armées | Samuel Henry, Benoit Henry |
| Thales | Delphine Anis, Eric Blaudez, Mael Rodon, Malika Elkharraz |
| Atos | Giulia Cernicchiaro, Mahamadou Diangana, Kang Du, Kevin Hua, Khadidja Hadj Henni, Manel Benyoussef, William Pantry |
| Pyannote.ai | Thomas Loup, Juan Coria, Jyoti Bisht |

---

## 3. Jeux de données (page Ressources d'Agorize → data.gouv.fr)

Métadonnées lues via l'API `https://www.data.gouv.fr/api/1/datasets/{slug}/` ; colonnes et lignes via `https://tabular-api.data.gouv.fr/api/resources/{id}/profile/`.

### 3.1 Fournis par Arcom

| Nom | Lien | Type | Format / taille | Accès | Contenu | ① | ② | ③ | ④ | Statut |
|---|---|---|---|---|---|---|---|---|---|---|
| Les Français et les fausses informations | https://www.data.gouv.fr/datasets/les-francais-et-les-fausses-informations | Sondage | 5 fichiers, 24,3 Mo | Libre, LOv2 | Terrain 14–26/11/2025. Base « informations » (trade-off) : 15,5 Mo, 20 010 lignes × 1 103 colonnes. Base « individus » : 7,9 Mo, 2 001 répondants. 2 datamaps + guide (772 Ko) | ❌ | ❌ | ➖ (quels faux contenus sont crus) | ❌ | ouvert |
| Les Français et l'information – Baromètre | https://www.data.gouv.fr/datasets/les-francais-et-linformation-barometre | Sondage | 8 fichiers, 27,3 Mo | Libre, LOv2 | Période 22/11/2023 → 23/07/2025, granularité régionale. CSV 2026 : 14,8 Mo (**lignes non vérifiées**) + datamap + guide ; base 2024 txt (5,5 Mo) et xlsx (5,3 Mo) + datamap + questionnaire | ❌ | ❌ | ➖ (confiance par média / réseau) | ❌ | ouvert |
| État de la mésinformation climatique dans les médias audiovisuels en 2025 (OME) | https://www.data.gouv.fr/datasets/etat-de-la-mesinformation-et-desinformation-climatique-dans-les-medias-audiovisuels-en-2025 | Agrégats | 3 CSV, 38 Ko | Libre, ODbL | misinformation_per_media (18 l. × 8 col.) · disinformation_narratives_with_debunks (19 l. × 4 col.) · evolution (457 l. × 6 col.). TV/radio uniquement | ❌ | ❌ | ➖ (19 récits + démentis = exemples de narratifs) | ❌ | ouvert |

### 3.2 Fournis par l'Arcep (télécoms)

| Nom | Lien | Format / taille | Accès | Contenu | ①②③④ | Statut |
|---|---|---|---|---|---|---|
| Baromètre du numérique | https://www.data.gouv.fr/datasets/barometre-du-numerique | CSV 2007–2025 : 268,3 Mo (49 690 l. × 1 195 col.) · CSV 2025 : 21,6 Mo (4 145 l. × 282 col. : POND, SEXE, ANNEE, DIPL5, ENVIA, CONFIA, AGGLO5…) · 2 dictionnaires xlsx | ODbL, MAJ 09/02/2026 | Sondage usages numériques | ③ ➖ (usages réseaux sociaux par profil) ; ①②④ ❌ | ouvert |
| Ressources en numérotation téléphonique | https://www.data.gouv.fr/datasets/ressources-en-numerotation-telephonique | 10 CSV, 4,6 Mo (extranet.arcep.fr/uploads/*.csv) | LO, hebdo | MAJNUM 21 408 l. (Mnémo, EZABPQM, Territoire, Tranche_Debut, Tranche_Fin, Date_Attribution) · GELNUM 2 065 · MAJPORTA 1 515 · MAJCPSN 5 706 · MAJRIO 239 · MAJSDT 19 · MAJNFB 20 · MAJCPSI 169 | ❌ (piste lointaine : numéros de comptes SMS/arnaques) | ouvert |
| Identifiants de communications électroniques | https://www.data.gouv.fr/datasets/identifiants-de-communications-electroniques | 1 CSV, 1 623 l. (extranet.arcep.fr/uploads/identifiants_CE.csv) | Libre | RCS_ACTEUR, SIRET_ACTEUR, CODE_OPERATEUR, ATTRIB_RESS_NUM, IDENTITE_OPERATEUR, ADRESSE_COMPLETE_ACTEUR, DATE_DECLARATION_OPERATEUR | ❌ | ouvert |
| Expérimentations 5G | https://www.data.gouv.fr/datasets/experimentations-5g | CSV 38 Ko (95 l. × 32 col. : Fin, Début, Commune, Région, Latitude, Longitude…) + schéma JSON 9 Ko | Libre | 17/10/2023 → 31/03/2029 | ❌ | ouvert |
| Qualité des réseaux en fibre optique | https://www.data.gouv.fr/datasets/qualite-des-reseaux-en-fibre-optique | 4 CSV, 533 Ko | LOv2, trimestriel | Nov. 2022 → 2026. Par réseau 4 221 l. (OI, dep_nom, periode, dep_code, perimetre, maison_mere, taux_pannes…) · maison-mère 561 · national 36 · raccordements 412 | ❌ | ouvert |
| Observatoire du courrier et du colis | https://www.data.gouv.fr/datasets/observatoire-du-courrier-et-du-colis | 1 xlsx, 67 Ko | Libre | 2005–2025 | ❌ | ouvert |
| Enquête annuelle pour un numérique soutenable | https://www.data.gouv.fr/datasets/enquete-annuelle-pour-un-numerique-soutenable | 2 xlsx, 89 Ko | Libre | — (colonnes non vérifiées) | ❌ | ouvert |
| Observatoire des communications électroniques | https://www.data.gouv.fr/datasets/observatoire-des-communications-electroniques | 4 xlsx, 446 Ko | Libre | 2000–2024, trimestriel | ❌ | ouvert |
| Statistiques IPv6 | https://www.data.gouv.fr/datasets/statistiques-ipv6 | data-ipv6.csv 2,0 Mo (35 112 l. : an, fb, ISO, date, pays, rang, apnic, akamai, global, google, rang_tous_pays) · JSON 3,8 Mo · geojson 4,2 Mo (arcep.s3.rbx.io.cloud.ovh.net) | LOv2, mensuel | 10/2013 → 10/2026 | ❌ | ouvert |
| Bilan annuel de J'alerte l'Arcep | https://www.data.gouv.fr/datasets/bilan-annuel-de-jalerte-larcep | 1 zip, 8,0 Mo | Libre | 2020–2025 (contenu du zip non vérifié) | ❌ | ouvert |
| Mon Réseau Mobile | https://www.data.gouv.fr/datasets/mon-reseau-mobile | 5 CSV + 1 GPKG (data.arcep.fr/mobile/…) | LO, trimestriel | 03/2025 → 03/2026, départemental. **Taille et colonnes non vérifiées** (API tabulaire en échec) | ❌ | partiel |
| Ma connexion internet | https://www.data.gouv.fr/datasets/ma-connexion-internet | 11 fichiers : 2 xlsx (1,9 Mo et 33,6 Mo) + 8 CSV (data.arcep.fr/fixe/maconnexioninternet/…) | LOv2, trimestriel | 09/2019 → 06/2026. **Tailles des CSV non vérifiées** | ❌ | partiel |
| Base de population | https://www.data.gouv.fr/datasets/base-de-population | 116 fichiers (7z, geojson, json, txt), 2,2 Go | Libre | Outre-mer | ❌ | ouvert |
| Le marché du haut et très haut débit fixe | https://www.data.gouv.fr/datasets/le-marche-du-haut-et-tres-haut-debit-fixe-deploiements | 174 fichiers, 24,3 Go (ex. 2026T2-Immeuble.zip 834,7 Mo ; commune.zip 32,7 Mo) | Libre | 2016 → 06/2026, communal. « Relevé géographique 2026 » : 34 919 l. × 24 col. | ❌ | ouvert |
| Sites indisponibles | https://www.data.gouv.fr/datasets/sites-indisponibles | 2 508 fichiers, 1,2 Go | Libre, quotidien | CSV quotidiens 28 col. (fin, lat, data, date, long, voix, operateur, code_insee, raison, region…) | ❌ | ouvert |

### 3.3 Fournis par SGDSN / VIGINUM — dépôts GitHub (**les plus utiles**)

Lien racine : https://github.com/VIGINUM-FR/ — accès libre.

| Nom | Lien direct | Type | Format / taille | Contenu | ① | ② | ③ | ④ | Statut |
|---|---|---|---|---|---|---|---|---|---|
| **Rapports-Techniques** (IoC STIX) | https://github.com/VIGINUM-FR/Rapports-Techniques | Jeu de données (IoC) | STIX 2.1 JSON + CSV | **RRN (06/2023)** : 352 domain-name, 23 user-account, 36 attack-pattern ; CSV NDD_RRN 638 l. (`domain name`, `created on`). **Portal Kombat (02/2024)** : 534 channel, 13 ipv4, 21 attack-pattern ; CSV 372 l. (domain, create date, first seen, type). **Matriochka (06/2024)** : **16 comptes X**, 59 identités dont 52 organisations ciblées (Le Monde, Le Parisien, RFI, BBC, EDMO…), 52 attack-pattern, 214 relations (dont 89 « targets »). **BIG (12/2024)** : 3 domaines, 13 media-content | ✅ (graines de collecte) | ✅ (nœuds + relations « cible ») | ✅ (étiquettes vérité terrain) | ✅ (listes de surveillance) | ouvert, téléchargé |
| **D3lta** | https://github.com/VIGINUM-FR/D3lta | Outil (Python) | MIT ; v1.0.0 : synthetic_dataset_documents.csv (790 053 o) + synthetic_dataset_pairs_unbalanced.csv (629 597 371 o) ; v1.0.2 : wheel | Détection de quasi-doublons de textes (copier-coller coordonné) | ➖ | ✅ (arêtes « même texte ») | ✅ | ✅ | ouvert |
| **DISARM-FR** | https://github.com/VIGINUM-FR/DISARM-FR | Référentiel | DISARM_vf.pdf (2,9 Mo) + traduction_disarm.xlsx (84 857 o) | Traduction FR du cadre DISARM (tactiques / techniques des MOI) | ❌ | ➖ | ✅ (vocabulaire des règles) | ➖ | ouvert |
| **Doctrine-OpenCTI** | https://github.com/VIGINUM-FR/Doctrine-OpenCTI | Doc | PDF FR 1,4 Mo, EN 2,07 Mo | Comment VIGINUM modélise un MOI dans OpenCTI (STIX) | ❌ | ✅ (modèle de données) | ➖ | ➖ | ouvert |

---

## 4. Rapports, guides et pages (Ressources d'Agorize)

| Nom | Lien direct | Type | Format / taille | Accès | Contenu utile | ① | ② | ③ | ④ | Statut |
|---|---|---|---|---|---|---|---|---|---|---|
| VIGINUM – Sensibilisation (Académie de la LMI) | https://www.sgdsn.gouv.fr/viginum/academie-de-la-lmi/sensibilisation | Page | HTML (15/05/2026) | Libre | Kits, chaîne YouTube @VIGINUM, panneaux, podcast « le débrief de Clara et Raphaël », liens Lumni, Educ'Arte, Grand Mercredi, dossier CLEMI 2026, guide UNESCO | ❌ | ❌ | ➖ | ❌ | ouvert |
| VIGINUM – Rapport municipales 2026 | (fourni en pièce jointe ; page SGDSN) | Rapport | PDF FR 1 816 610 o (31 p.) · EN 1 832 089 o | Libre | Bilan des ingérences pendant les municipales 2026 (ex. Rokh Solis, Storm-1516) | ➖ (IoC à extraire) | ➖ | ✅ (cas réels) | ➖ | ouvert |
| Stratégie nationale de lutte contre les manipulations de l'information | page SGDSN (11/02/2026) | Rapport | PDF FR 829 080 o · EN 700 921 o | Libre | Cadre stratégique | ❌ | ❌ | ➖ | ❌ | ouvert |
| Rapport VIGINUM (DITP) | https://www.modernisation.gouv.fr/files/2026-02/Lutter-contre-les-manipulations-de-linformation_Rapport-VIGINUM.pdf | Rapport | PDF 3 102 493 o | Libre | Publié 11/02/2026, MAJ 19/02/2026 | ❌ | ❌ | ➖ | ❌ | ouvert |
| Arcom – Les Français et les fausses informations | https://www.arcom.fr/se-documenter/etudes-et-donnees/etudes-bilans-et-rapports-de-larcom/les-francais-et-les-fausses-informations | Étude | Synthèse PDF 50 624 532 o · étude 52 389 569 o | Libre | 24/03/2026 ; résultats du sondage (jeu 3.1) | ❌ | ❌ | ➖ | ❌ | ouvert |
| Arcom – Les Français et l'information (1re éd.) | https://www.arcom.fr/se-documenter/etudes-et-donnees/etudes-bilans-et-rapports-de-larcom/les-francais-et-linformation | Étude | PDF 1 375 612 o · guide 90 794 o · base xlsx 5 308 201 o · datamap 89 956 o | Libre | 14/03/2024 | ❌ | ❌ | ➖ | ❌ | ouvert |
| Arcom – Les Français et l'information (2e éd.) | https://www.arcom.fr/se-documenter/etudes-et-donnees/etudes-bilans-et-rapports-de-larcom/les-francais-et-linformation-2eme-edition | Étude | PDF 3 946 823 o | Libre | 29/01/2026 | ❌ | ❌ | ➖ | ❌ | ouvert |
| Arcom – Bilan LMI sur les plateformes 2026 | https://www.arcom.fr/se-documenter/etudes-et-donnees/etudes-bilans-et-rapports-de-larcom/lutte-contre-la-manipulation-de-linformation-sur-les-plateformes-en-ligne-bilan-2026 | Rapport | PDF 1 205 518 o | Libre | 24/03/2026 ; ce que font les plateformes (DSA) | ❌ | ❌ | ➖ | ➖ | ouvert |
| Arcom – Rapport municipales | https://www.arcom.fr/se-documenter/etudes-et-donnees/etudes-bilans-et-rapports-de-larcom/rapport-sur-le-traitement-des-elections-municipales-par-les-medias-audiovisuels-et-les-plateformes-en-ligne | Rapport | PDF 658 841 o + communiqué 158 876 o | Libre | 09/07/2026 | ❌ | ❌ | ➖ | ❌ | ouvert |
| Arcom – Rapport campagnes 2024 (européennes + législatives) | https://www.arcom.fr/se-documenter/etudes-et-donnees/etudes-bilans-et-rapports-de-larcom/rapport-sur-les-campagnes-electorales-2024-elections-europeennes-et-elections-legislatives | Rapport | PDF 12 582 917 o | Libre | 13/12/2024 | ❌ | ❌ | ➖ | ❌ | ouvert |
| Arcom/CIANum – Module pédagogique « IA et information » | https://www.arcom.fr/sites/default/files/2025-10/Arcom-module-pedagogique-IA-et-information-enjeux-et-outils-pour-un-usage-eclaire.pdf | Guide | PDF 456 096 o (HTTP 200) | Libre | Contenu **non lu (non vérifié)** | ❌ | ❌ | ➖ | ❌ | téléchargeable, non lu |
| Tremau – DSA database | https://tremau.com/resources/dsa-database/ | Base (tableaux Baserow publics) | HTML / tableaux intégrés | Libre (bannière cookies non acceptée) | Tables : VLOP/VLOSE, mesures d'exécution, évaluations des risques et audits, rapports de transparence, coordinateurs DSC, signaleurs de confiance, organes de règlement des litiges. « Tremau Analytics Hub » : 450+ rapports. MAJ « Last Friday » | ❌ | ❌ | ➖ | ➖ (DSA art. 34/35/39/40) | ouvert |
| CNIL – Cahier IP n°7 | https://www.cnil.fr/sites/default/files/atoms/files/cnil_cahier_ip7-web.pdf | Rapport | PDF 4 573 291 o (HTTP 200) | Libre | Titre et contenu **non vérifiés** (taille seule) | ❌ | ❌ | ➖ | ❌ | taille vérifiée, non lu |
| CNIL/LINC – Livrable civic tech (08/11/2019) | https://www.cnil.fr/sites/default/files/atoms/files/20191108_vv_linc_livrable_vf_web.pdf | Rapport | PDF 1 657 806 o (HTTP 200) | Libre | Contenu **non vérifié** | ❌ | ❌ | ➖ | ❌ | taille vérifiée, non lu |
| LINC – « Civic Tech, un objet politique et technologique à identifier » | https://linc.cnil.fr/civic-tech-un-objet-politique-et-technologique-identifier | Article | HTML | Libre | Déborah Zribi, 19/06/2019 | ❌ | ❌ | ➖ | ❌ | ouvert (en-tête seul) |
| LINC – « Élections : quelles influences de l'IA sur notre vote ? » | https://linc.cnil.fr/elections-quelles-influences-de-lia-sur-notre-vote | Article | HTML | Libre | Alexis Leautier, 17/07/2024 | ❌ | ❌ | ➖ | ❌ | ouvert (en-tête seul) |
| LINC – « Le Renseignement en Sources Ouvertes… » | https://linc.cnil.fr/le-renseignement-en-sources-ouvertes-faire-le-lien-entre-vos-activites-sur-le-web | Article | HTML | Libre | 05/02/2024 ; OSINT et données perso (auteur non relevé) | ➖ (limites légales de la collecte) | ❌ | ❌ | ❌ | ouvert (en-tête seul) |
| CNIL – air 2026 | https://www.cnil.fr/fr/air2026 | Page événement | HTML (28/09/2026) | Libre, inscription | Événement du lundi 16/11/2026 à 14h : protection des droits des électeurs, ingérences étrangères, éthique des communications politiques (déjà passé) | ❌ | ❌ | ➖ | ❌ | ouvert |
| Légifrance – Délibération CNIL n° 2025-108 du 06/11/2025 | https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000053459708 | Texte juridique | HTML (JORF n°0036 du 12/02/2026) | Libre | Avis sur le décret « missions et moyens » de VIGINUM : la CNIL prend acte de l'élargissement des sources de données personnelles collectées et de l'allongement des durées de conservation ; garanties de minimisation dès la phase de veille/détection | ➖ (cadre légal de la collecte) | ❌ | ❌ | ➖ | ouvert (extrait) |
| ACM – Actes du 2nd Workshop on Deepfake, Deception, and Disinformation Security | https://dl.acm.org/doi/proceedings/10.1145/3843205 | Actes scientifiques | HTML (articles PDF, accès éventuellement payant — non vérifié ; proxy ENSAM possible) | Libre (sommaire) | 15–19/11/2026. Liste chargée partielle (11 titres), surtout deepfakes audio/vidéo. À lire : « Countering Disinformation Campaigns and Narratives: An Innovative Graph-Based Solution for Malicious Content Analysis, Detection, and Visualization » | ❌ | ✅ (article graphe) | ✅ | ➖ | ouvert (sommaire partiel) |
| Marion Seigneurin (Design en Recherche) | https://designenrecherche.org/membres/marion-seigneurin/ | Fiche chercheuse | HTML | Libre | Thèse (inscrite 2024, IMT-BS / Paris-Saclay, LITEM) : « La lutte contre la désinformation sur les réseaux sociaux : analyse et évaluation d'interfaces de contre-mesures dans le cadre du DSA ». Contact : marion.seigneurin@imt-bs.eu · site seigneurin.com | ❌ | ❌ | ➖ (UX des contre-mesures) | ➖ | ouvert |

**Vidéos** : aucune vidéo directe dans la liste des ressources ; seule la chaîne YouTube @VIGINUM est citée depuis la page Sensibilisation (**contenu des vidéos non vérifié**).

---

## 5. Ressources extérieures (citées par le mentor, les rapports ou nos recherches)

| Nom | Lien | Type | Contenu / accès | ① | ② | ③ | ④ | Statut |
|---|---|---|---|---|---|---|---|---|
| Antibot4Navalny | compte X @antibot4navalny (+ leur site) | Veille bénévole | 38 opérations Matriochka relevées dans `verite_terrain/antibot4navalny_operations_2026.csv` ; les captures ne montrent **aucun pseudo de bot lisible** | ✅ (dates, cibles) | ➖ | ✅ (étiquettes d'opérations) | ✅ | ouvert |
| Rapport VIGINUM Storm-1516 (07/05/2025) | pièce jointe (TLP:CLEAR) | Rapport | IoC CopyCop/Storm-1516 → `signatures/storm1516_iocs.yaml` (300 domaines, 22 médias de blanchiment, 15 sites, 32 comptes, 16 IP) | ✅ | ✅ | ✅ | ✅ | ouvert |
| Gnida Project | site du projet (lien non relevé ici) | Veille | 11 domaines Storm-1516 ajoutés aux IoC | ✅ | ➖ | ➖ | ✅ | ouvert (plus tôt) |
| Reset Tech – « Monetized slopaganda » | pièce jointe PDF | Rapport | Programmes de monétisation → clickbait politique IA et usurpation de médias | ➖ | ➖ | ✅ | ➖ | ouvert |
| monetization.wtf | https://monetization.wtf | Site | **Non vérifié** : erreur de certificat dans Chrome, non contournée | ? | ? | ? | ? | bloqué |
| minet (médialab Sciences Po) | https://github.com/medialab/minet | Outil de collecte | Libre (Python/CLI) ; scrape web, YouTube, Telegram, etc. | ✅ | ➖ | ❌ | ➖ | connu, non testé |
| twscrape | https://github.com/vladkens/twscrape | Outil de collecte X | Demande un compte X (utiliser un compte secondaire) | ✅ | ✅ | ❌ | ✅ | connu, non testé |
| Zeeschuimer | https://github.com/digitalmethodsinitiative/zeeschuimer | Extension navigateur | Capture les posts affichés (X, TikTok, Instagram…) pendant la navigation | ✅ | ✅ | ❌ | ➖ | connu, non testé |
| API publique Bluesky | https://public.api.bsky.app/xrpc/ | API | Libre, sans compte (getAuthorFeed, getPostThread, getQuotes…) ; utilisée par `moitrack/collect_bluesky.py` | ✅ | ✅ | ✅ | ✅ | **non testée en réel** (bac à sable bloqué) |

---

## 6. Ce qui reste non vérifié

1. Critères de notation de la finale (non publiés).
2. Pages Agorize Sponsors et Équipes.
3. Contenu des 2 PDF CNIL (cahier IP7, livrable civic tech) et du module pédagogique Arcom.
4. Tailles/colonnes de « Mon Réseau Mobile », « Ma connexion internet » et nombre de lignes du CSV Arcom 2026.
5. monetization.wtf (certificat invalide) ; accès aux PDF des articles ACM.

---

## 7. Conséquence pour notre projet (moitrack)

- **Vérité terrain disponible tout de suite** : les 16 comptes X de Matriochka du STIX VIGINUM (sumanadevi97142, Bohyun579659, lansahoupe67580, m7w8rYlG7Xxqq1B, Ben990589695027, EDarcie72771, DeniseWill5123, KabilashChoudh1, LachelleNa61051, MalaVik96720930, wosuhitsu1972, lingvetsde10091, pritchett69486, cierra33586, GonsalvesI76113, daynisdagu47968) + les 52 organisations ciblées → étiquettes pour `evaluate()`.
- **Graphe** : nœuds = comptes/domaines des STIX et IoC Storm-1516 ; arêtes = citations (Bluesky/X) + quasi-doublons D3lta.
- **Données officielles data.gouv** : à citer comme contexte seulement (Arcom, OME) ; ne pas les vendre comme source du graphe.
