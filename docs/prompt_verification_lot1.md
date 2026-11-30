# Vérification humaine des comptes (via Claude web)

Coller le lot 1 dans Claude web, puis le lot 2 dans une nouvelle conversation. Copier ses réponses CSV dans `verite_terrain/verification_lot1_reponses.csv` (un seul en-tête). La clé (qui est en alerte / témoin) est dans `verite_terrain/verification_lot1_cle.csv` : ne pas la montrer à Claude web.

## Lot 1 sur 2 (comptes 1 à 21)

```
Je travaille sur un projet de détection de la campagne de désinformation russe « Matriochka »
(hackathon VIGINUM, décembre 2026). Je dois faire vérifier une liste de comptes X par un regard humain.
Tu as accès à mon navigateur, où mon compte X est connecté.

RÈGLES IMPORTANTES
- Observe seulement : ne suis personne, ne like rien, ne réponds à rien, ne signale rien.
- Ne devine jamais. Si tu n'es pas sûr, réponds « inconnu ». Si le compte n'existe plus ou est suspendu,
  réponds « introuvable ».
- La liste mélange des comptes ordinaires et des comptes peut-être suspects. Juge chaque compte pour lui-même.

POUR CHAQUE COMPTE (ouvre https://x.com/<pseudo>, puis l'onglet « Réponses ») :
regarde la date de création, la bio, les abonnés, les ~30 derniers posts et réponses, les langues utilisées.

Signes typiques de Matriochka (sources : VIGINUM 2024, Antibot4Navalny 2026) :
- vidéos ou fausses « unes » aux couleurs de vrais médias (BFM, Le Monde, France 24, 20 Minutes…) avec de
  fausses accusations, par exemple contre des membres de l'équipe de campagne de Raphaël Glucksmann ;
- réponses sous les posts de médias, de fact-checkers ou de personnalités qui citent ce genre de vidéo, souvent
  avec un texte très court, ou qui demandent « c'est vrai ? » ou « @Grok, peux-tu vérifier ? » ;
- compte ancien qui se réveille après un long silence, dans une autre langue et sur un autre sujet
  (compte piraté ou revendu) ;
- compte très récent, sans bio, sans abonnés, qui ne fait que ça.
Attention : un militant ou un internaute très engagé, même virulent ou partisan, n'est PAS un bot.

VERDICTS POSSIBLES :
  bot_moi       = compte qui semble faire partie de Matriochka (ou d'une campagne coordonnée du même type)
  suspect_autre = compte inauthentique ou automatisé, mais sans lien visible avec Matriochka
  humain        = compte qui paraît tenu par une vraie personne
  inconnu       = impossible de trancher
  introuvable   = compte suspendu, supprimé ou protégé

RÉPONSE : uniquement un bloc CSV, une ligne par compte, avec cet en-tête exact :
n,handle,verdict,confiance,preuve,lien
- confiance : 1 (faible), 2 (moyenne) ou 3 (forte)
- preuve : une phrase courte, entre guillemets, avec ce que tu as vu
- lien : l'URL du post le plus parlant (ou vide)

COMPTES À VÉRIFIER :
1. ZelmaMarilse
2. tulipe28134521
3. Valdejean127127
4. Lemalaguista
5. chomel78066335
6. Joeantigenocid
7. AlerteDebunk
8. JeanPierreOli
9. rad_aseld
10. MoiduQuebec
11. Gabriel59301625
12. AgoraFRA
13. Pilouc9hk
14. mtzfdei
15. Popotiron2016
16. Goldorak42000
17. Frexitmnami
18. Mbapp2021
19. 6srvznm65f
20. dave_wicked
21. Mtiti5443
```

## Lot 2 sur 2 (comptes 22 à 42)

```
Je travaille sur un projet de détection de la campagne de désinformation russe « Matriochka »
(hackathon VIGINUM, décembre 2026). Je dois faire vérifier une liste de comptes X par un regard humain.
Tu as accès à mon navigateur, où mon compte X est connecté.

RÈGLES IMPORTANTES
- Observe seulement : ne suis personne, ne like rien, ne réponds à rien, ne signale rien.
- Ne devine jamais. Si tu n'es pas sûr, réponds « inconnu ». Si le compte n'existe plus ou est suspendu,
  réponds « introuvable ».
- La liste mélange des comptes ordinaires et des comptes peut-être suspects. Juge chaque compte pour lui-même.

POUR CHAQUE COMPTE (ouvre https://x.com/<pseudo>, puis l'onglet « Réponses ») :
regarde la date de création, la bio, les abonnés, les ~30 derniers posts et réponses, les langues utilisées.

Signes typiques de Matriochka (sources : VIGINUM 2024, Antibot4Navalny 2026) :
- vidéos ou fausses « unes » aux couleurs de vrais médias (BFM, Le Monde, France 24, 20 Minutes…) avec de
  fausses accusations, par exemple contre des membres de l'équipe de campagne de Raphaël Glucksmann ;
- réponses sous les posts de médias, de fact-checkers ou de personnalités qui citent ce genre de vidéo, souvent
  avec un texte très court, ou qui demandent « c'est vrai ? » ou « @Grok, peux-tu vérifier ? » ;
- compte ancien qui se réveille après un long silence, dans une autre langue et sur un autre sujet
  (compte piraté ou revendu) ;
- compte très récent, sans bio, sans abonnés, qui ne fait que ça.
Attention : un militant ou un internaute très engagé, même virulent ou partisan, n'est PAS un bot.

VERDICTS POSSIBLES :
  bot_moi       = compte qui semble faire partie de Matriochka (ou d'une campagne coordonnée du même type)
  suspect_autre = compte inauthentique ou automatisé, mais sans lien visible avec Matriochka
  humain        = compte qui paraît tenu par une vraie personne
  inconnu       = impossible de trancher
  introuvable   = compte suspendu, supprimé ou protégé

RÉPONSE : uniquement un bloc CSV, une ligne par compte, avec cet en-tête exact :
n,handle,verdict,confiance,preuve,lien
- confiance : 1 (faible), 2 (moyenne) ou 3 (forte)
- preuve : une phrase courte, entre guillemets, avec ce que tu as vu
- lien : l'URL du post le plus parlant (ou vide)

COMPTES À VÉRIFIER :
22. AVNEESH94972824
23. SWAN47809183
24. jean2normandie
25. mehdimillesbal
26. Madame_Escargot
27. Exit_UE_27
28. rmgeus
29. STaibao
30. ChangdarChayan
31. ZQQQQup
32. LLacoste79324
33. ThomasH37840347
34. youpi370
35. nobody38604592
36. RatixStave
37. vaseline_s37680
38. Algrieny2n
39. El_famoso_28
40. Niteesh445
41. Lolo3121lb
42. moxiqingnixe9r
```
