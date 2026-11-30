Fais-moi un diagramme d'architecture animé, pro et très visuel, de notre pipeline de détection de
désinformation, avec les logos des technologies. Carte blanche totale : je veux quelque chose d'impressionnant.

Projet : moitrack, hackathon VIGINUM « Désinformation et Souveraineté démocratique » (Grand Palais, déc. 2026).
Il traque un mode opératoire russe documenté (« Matriochka » : fausses vidéos aux couleurs de vrais médias,
publiées par des comptes piratés) et explique chaque alerte. L'analyste humain valide.

SOURCES (entrées)
- VIGINUM : rapports Matriochka et Storm-1516 + indicateurs STIX (GitHub) → comptes et sites connus
- Antibot4Navalny, Gnida Project (veille OSINT) → posts signalés, sites
- Liste de comptes cibles (médias, fact-checkers, équipe de campagne visée)

PIPELINE
1. Signature — YAML : 20 règles d'analyste sourcées + 300 sites Storm-1516
2. Collecte — Python + twscrape → X (API GraphQL) ; 3 modes : cibles, boule de neige depuis les comptes
   connus, temps réel (toutes les 30 min) → JSONL brut. [Bluesky API : code prêt, pas encore testé]
3. Normalisation — pandas → tables posts / comptes
4. Vision — OpenCV (images des vidéos) → RapidOCR / ONNX Runtime (texte à l'écran) → imagehash
   (empreinte : même vidéo chez plusieurs comptes)
5. Détection — moteur de règles → score + preuve + source pour chaque compte
6. Graphe — NetworkX (comptes reliés : répond / cite / tague / même site ; groupes suspects, Louvain)
   → export Gephi (GEXF) + vue web vis-network
7. IA — scikit-learn : modèle sur le compte + ses voisins du graphe
8. Sorties — rapport HTML (Jinja2), graphe interactif, CSV, alertes temps réel
9. Boucle humaine — vérification à l'aveugle (analyste assisté par Claude) → étiquettes → réévaluation
   et réentraînement de l'IA
Qualité : pytest. Tout tourne en local sur un PC (sans GPU), sauf la collecte.

PRÉVU (pas encore fait)
- D3lta (outil VIGINUM, textes quasi identiques entre comptes)
- LLM local (Ollama) pour résumer chaque groupe suspect, sans que les données sortent
- GNN (réseau de neurones sur graphe)
- Bluesky / Tumblr, Storm-1516
- Apprentissage fédéré entre organismes

Libellés en français. Une seule proposition, la plus folle et la plus créative possible.
