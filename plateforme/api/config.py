"""Chemins utilisés par le serveur de la plateforme. Le serveur LIT les sorties du pipeline ; il n'écrit que
dans sa propre base SQLite (dans data/, hors de git : elle contient des avis sur des comptes réels)."""
from __future__ import annotations

import os
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]          # dossier du projet moi_track
SORTIES = RACINE / "sorties"
STORE = RACINE / "data" / "store"
MEDIA = RACINE / "data" / "media"
OCR = RACINE / "data" / "media_ocr.jsonl"
AUDIO = RACINE / "data" / "media_audio.jsonl"
KEYFRAMES = RACINE / "data" / "vision" / "keyframes.parquet"
RECHERCHE_IMAGE = RACINE / "data" / "vision" / "recherche_references.csv"
VERITE = RACINE / "verite_terrain"
OPERATIONS_CSV = VERITE / "antibot4navalny_operations_2026.csv"
REFERENCES = VERITE / "references_visuelles"
BASE = RACINE / "data" / "plateforme.sqlite"
EQUIPE = Path(__file__).resolve().parent / "equipe.json"
EQUIPE_EXEMPLE = Path(__file__).resolve().parent / "equipe.exemple.json"
WEB_DIST = RACINE / "plateforme" / "web" / "dist"

# Passage affiché : MOITRACK_PASSAGE=<nom du dossier dans sorties/>, sinon l'export le plus récent.
PASSAGE = os.environ.get("MOITRACK_PASSAGE")
OLLAMA = os.environ.get("MOITRACK_OLLAMA", "http://127.0.0.1:11434")
MODELE = os.environ.get("MOITRACK_MODELE", "qwen3:8b")
