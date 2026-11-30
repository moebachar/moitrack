"""Chaîne de nuit (30 nov. → 1er déc. 2026) : tout le chemin du lot 3, sans intervention.

    python -m moitrack.nuit          → journal : data/nuit.log ; résumé : data/nuit_resume.json

Étapes (chacune dans son propre processus ; une étape ne démarre que si les précédentes ont réussi) :
  1. attendre la fin du texte à l'écran ET de la voix des vidéos X (gardien : relance une passe arrêtée) ;
  2. index visuel à jour (vision.embed, reprenable) ;  3. « même vidéo » (vision.dedup) ;
  4. « même texte » (textdup) ;  5. passage GELÉ signature v3.1 → sorties/lot3_gel ;
  6. graphe hétérogène + 7. GNN réentraîné ;  8. export JSON avec les nouveaux scores ;
  9. recherche par l'image (captures d'experts, seuil figé 0,72 ; mosaïque d'étalonnage exclue) ;
 10. tirage du lot 3 (moitrack/lot3.py, protocole figé) + prompts pour Claude web.
Le texte à l'écran des vidéos Telegram continue en parallèle (même carte) ; leur voix est faite dans le cloud.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

LOG = Path("data/nuit.log")
RESUME = Path("data/nuit_resume.json")
PY = sys.executable
X_RAW = ["data/raw_x_boule.jsonl", "data/raw_x_boule2.jsonl", "data/raw_x_lot2_cibles.jsonl",
         "data/raw_x_boule3.jsonl", "data/raw_x_experts_30nov.jsonl"]
SIG = "signatures/matriochka_v3.yaml"
GEL = "sorties/lot3_gel"
CALIBRATION = "antibot_25nov_glucksmann.jpg"     # servi à fixer le seuil : exclu de la famille « image »


def log(msg: str) -> None:
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def remaining_x() -> tuple[int, int]:
    from .media.extract import _done_ids
    from .media.store import read_manifest
    man = [r for r in read_manifest(Path("data/media")).values()
           if r.get("etat") == "ok" and r["media_id"].startswith("x:")]
    do, da = _done_ids(Path("data/media_ocr.jsonl")), _done_ids(Path("data/media_audio.jsonl"))
    return (sum(r["media_id"] not in do for r in man),
            sum(r["kind"] == "video" and r["media_id"] not in da for r in man))


def running(pattern: str) -> bool:
    import psutil
    return any(pattern in " ".join(p.info["cmdline"] or []) for p in psutil.process_iter(["cmdline"]))


def start_detached(args: list[str], logfile: str) -> None:
    f = open(logfile, "a", encoding="utf-8")
    subprocess.Popen([PY, "-m", *args], stdout=f, stderr=subprocess.STDOUT,
                     creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))


def stop(pattern: str) -> int:
    import psutil
    n = 0
    for p in psutil.process_iter(["cmdline"]):
        if pattern in " ".join(p.info["cmdline"] or []):
            try:
                p.kill()
                n += 1
            except psutil.Error:
                pass
    return n


def wait_extraction(poll_s: int = 300) -> None:
    paused = False
    while True:
        o, a = remaining_x()
        log(f"attente extraction X : texte à l'écran {o} restants, voix {a} restants")
        if o == 0 and a == 0:
            return
        if o == 0 and a and not paused and running("extract --passe ocr"):
            # le texte X est fini : l'OCR passerait aux vidéos Telegram et partagerait la carte avec la voix X
            # (chemin du lot 3). On la met en pause ; elle reprend à la fin de la chaîne (rien n'est perdu).
            log(f"texte X terminé : OCR Telegram mis en pause pour laisser la carte à la voix X ({stop('extract --passe ocr')} processus)")
            paused = True
        if o and not running("extract --passe ocr"):
            log("gardien : passe OCR arrêtée avant la fin → relance")
            start_detached(["moitrack.media.extract", "--passe", "ocr"], "data/extract_ocr.log")
        if a and not running("extract --passe audio"):
            log("gardien : passe voix arrêtée avant la fin → relance (X seulement)")
            start_detached(["moitrack.media.extract", "--passe", "audio", "--plateformes", "x"], "data/extract_audio.log")
        time.sleep(poll_s)


def step(name: str, args: list[str], resume: dict) -> bool:
    log(f"▶ {name} : python -m {' '.join(args)}")
    t0 = time.time()
    with open(f"data/nuit_{name}.log", "w", encoding="utf-8") as f:
        r = subprocess.run([PY, "-m", *args], stdout=f, stderr=subprocess.STDOUT)
    dt = round((time.time() - t0) / 60, 1)
    ok = r.returncode == 0
    resume["etapes"].append({"etape": name, "ok": ok, "minutes": dt, "journal": f"data/nuit_{name}.log"})
    RESUME.write_text(json.dumps(resume, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"{'✔' if ok else '✘ ÉCHEC'} {name} ({dt} min){'' if ok else ' — voir data/nuit_' + name + '.log ; arrêt de la chaîne'}")
    return ok


def main() -> None:
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    resume = {"debut": datetime.now().isoformat(timespec="seconds"), "commit_gele": commit, "etapes": []}
    log(f"=== chaîne de nuit — code gelé au commit {commit} ===")
    wait_extraction()
    resume["extraction_x_terminee"] = datetime.now().isoformat(timespec="seconds")
    refs = [str(p) for p in sorted(Path("verite_terrain/references_visuelles").glob("*.jpg")) if p.name != CALIBRATION]
    refs_args = [x for r in refs for x in ("--ref", r)]
    steps = [
        ("index_visuel", ["moitrack.vision.embed"]),
        ("meme_video", ["moitrack.vision.dedup"]),
        ("meme_texte", ["moitrack.textdup", "--store", "data/store"]),
        ("passage_gele", ["moitrack.cli", "--raw", *X_RAW, "--signature", SIG,
                          "--labels", "verite_terrain/labels_analyste.csv", "--out", GEL]),
        ("graphe", ["moitrack.hetero", "--comptes", f"{GEL}/comptes.csv", "--signature", SIG]),
        ("gnn", ["moitrack.gnn"]),
        ("export", ["moitrack.export", "--sortie", GEL, "--signature", SIG]),
        ("recherche_image", ["moitrack.vision.recherche", *refs_args, "--store", "data/store",
                             "--out", "data/vision/recherche_references.csv"]),
        ("tirage_lot3", ["moitrack.lot3", "--comptes", f"{GEL}/comptes.csv", "--gnn", "data/graph/scores_gnn.csv",
                         "--image", "data/vision/recherche_references.csv", "--seuil-image", "0.72"]),
    ]
    for name, args in steps:
        if not step(name, args, resume):
            break
    if not running("extract --passe ocr"):      # la carte est libre : l'OCR des vidéos Telegram reprend
        log("reprise de l'OCR (vidéos Telegram)")
        start_detached(["moitrack.media.extract", "--passe", "ocr"], "data/extract_ocr.log")
    resume["fin"] = datetime.now().isoformat(timespec="seconds")
    RESUME.write_text(json.dumps(resume, ensure_ascii=False, indent=1), encoding="utf-8")
    log("=== fin de la chaîne de nuit ===")


if __name__ == "__main__":
    main()
