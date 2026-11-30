# Vérification humaine à l'aveugle, lot 2 (via Claude web)

Coller chaque partie dans une NOUVELLE conversation Claude web, puis renvoyer les réponses CSV. Ne pas montrer la clé à Claude web.

## Partie 1 (comptes 101 à 121)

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
101. olivier_rouilly
102. Nopasaran_a
103. RogerioAni85995
104. NatUre57534638
105. zatchfcb
106. cinesthesian
107. FAULQUE141072
108. 764A
109. RetourBoxe
110. Wbalcerzak87
111. oneto_LPN
112. MBAYEMoctar
113. lamarmottedanse
114. RollandEduto
115. irenknik
116. DoussietClaude
117. MatthieuROBER12
118. NelsonRaulAvil3
119. dhmnbqs7sm
120. EdmondD06561791
121. leracismeab
```

## Partie 2 (comptes 122 à 132)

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
122. TrumpWorld_QQ
123. kyww_scy
124. djiqqa83823
125. AbFablancien
126. antibot4navalny
127. fffan54
128. may_flowerpot
129. iconredesign
130. Actarus8673
131. yena_jang_
132. Wiki2Fr
```
