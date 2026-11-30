"""Transcription de la voix sur un GPU dans le cloud (Colab / Kaggle), à résultats IDENTIQUES au local.

Décision de l'utilisateur (30 nov. 2026, 22 h) : la carte locale garde tout le chemin du lot 3 (X) ; le cloud
fait EN PARALLÈLE ce qui était prévu plus tard (voix des vidéos Telegram).
Minimisation des données (elles partent chez un tiers) :
  - on n'envoie QUE la piste son, déjà décodée ici (16 kHz, mono, entiers 16 bits : exactement ce que lit
    Whisper en local, sans perte) ; aucune image, aucun pseudo, aucune adresse de post ;
  - chaque fichier porte un numéro anonyme ; la correspondance numéro → média reste sur cette machine.
Même modèle et mêmes réglages qu'en local (faster-whisper 1.2.1, large-v3, int8, beam_size 5, vad_filter).

    python -m moitrack.media.cloud_kit exporter --plateforme telegram   → data/cloud/kit_voix_N.zip + notebook
    python -m moitrack.media.cloud_kit importer data/cloud/resultats_voix.jsonl

Pendant que le cloud travaille, la passe « voix » locale saute les médias confiés (data/cloud/confies.txt).
Si le cloud échoue : supprimer data/cloud/confies.txt et relancer la passe locale, elle les reprend.
"""
from __future__ import annotations

import argparse
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .extract import AUDIO_OUT, _done_ids, decode_audio, priorities
from .store import read_manifest

CLOUD = Path("data/cloud")
CONFIES = CLOUD / "confies.txt"
FASTER_WHISPER = "1.2.1"
CTRANSLATE2 = "4.9.1"


def confies() -> set[str]:
    return set(CONFIES.read_text(encoding="utf-8").split()) if CONFIES.exists() else set()


def remaining_videos(platform: str = "x", media_dir: str = "data/media") -> list[dict]:
    """Vidéos d'une plateforme sans voix transcrite, dans l'ORDRE de la passe locale (priorités)."""
    done = _done_ids(Path(AUDIO_OUT))
    prio = priorities()
    todo = [r for r in read_manifest(Path(media_dir)).values()
            if r.get("etat") == "ok" and r["kind"] == "video" and r["media_id"].startswith(platform + ":")
            and r["media_id"] not in done]
    todo.sort(key=lambda r: (prio.get(r["media_id"], 5), {"photo": 0, "gif": 1, "video": 2}.get(r["kind"], 3)))
    return todo


def export(part: float = 1.0, max_mo: float = 250, platform: str = "telegram") -> dict:
    """Prend la FIN de la liste (la passe locale continue par le début) : aucun média traité deux fois.
    Pistes en FLAC (compression SANS PERTE, vérifiée bit à bit), en plusieurs zips de ≤ max_mo Mo : le cloud
    peut commencer pendant que la suite s'envoie, et un envoi raté ne coûte qu'un morceau."""
    CLOUD.mkdir(parents=True, exist_ok=True)
    for old in CLOUD.glob("kit_voix*.zip"):
        old.unlink()
    todo = remaining_videos(platform)
    chosen = todo[len(todo) - int(round(len(todo) * part)):]
    corr, n_sans_son, n_illisibles, octets, k = {}, 0, 0, 0, 1
    z = zipfile.ZipFile(CLOUD / f"kit_voix_{k}.zip", "w", compression=zipfile.ZIP_STORED)
    size = 0
    for i, r in enumerate(chosen):
        anon = f"a{i:05d}"
        try:
            audio = decode_audio(r["path"])
        except Exception:                # fichier abîmé : la passe locale le notera en erreur, comme d'habitude
            n_illisibles += 1
            continue
        if audio is None or len(audio) < 1600:
            n_sans_son += 1          # la passe locale s'en charge (pas de son : réponse immédiate)
            continue
        flac = flac_bytes(np.round(audio * 32768.0).astype(np.int16))   # retour exact aux entiers décodés
        if size + len(flac) > max_mo * 1e6 and size:
            z.close()
            k += 1
            z = zipfile.ZipFile(CLOUD / f"kit_voix_{k}.zip", "w", compression=zipfile.ZIP_STORED)
            size = 0
        z.writestr(f"{anon}.flac", flac)
        size += len(flac)
        octets += len(flac)
        corr[anon] = r["media_id"]
    z.close()
    (CLOUD / "correspondance.json").write_text(json.dumps(corr, indent=0), encoding="utf-8")
    CONFIES.write_text("\n".join(corr.values()) + "\n", encoding="utf-8")
    write_notebook(CLOUD / "transcription_cloud.ipynb")
    return {"plateforme": platform, "videos_restantes": len(todo), "confiees_au_cloud": len(corr), "sans_son": n_sans_son,
            "illisibles": n_illisibles,
            "restent_en_local": len(todo) - len(chosen), "morceaux": k, "total_mo": round(octets / 1e6, 1)}


def flac_bytes(pcm: np.ndarray, sr: int = 16000) -> bytes:
    """Entiers 16 bits mono → FLAC (sans perte). Relu par PyAV, redonne exactement les mêmes entiers."""
    import io
    import av
    b = io.BytesIO()
    with av.open(b, "w", format="flac") as c:
        s = c.add_stream("flac", rate=sr, layout="mono")
        for i in range(0, len(pcm), sr):
            fr = av.AudioFrame.from_ndarray(pcm[i:i + sr].reshape(1, -1), format="s16", layout="mono")
            fr.sample_rate = sr
            for p in s.encode(fr):
                c.mux(p)
        for p in s.encode(None):
            c.mux(p)
    return b.getvalue()


def flac_to_pcm(data: bytes) -> np.ndarray:
    import io
    import av
    out = []
    with av.open(io.BytesIO(data)) as c:
        for fr in c.decode(audio=0):
            out.append(fr.to_ndarray().reshape(-1))
    return np.concatenate(out).astype(np.int16)


def import_results(path: str | Path, out: str | Path = AUDIO_OUT) -> dict:
    """Résultats du cloud → data/media_audio.jsonl (seulement les médias pas encore transcrits)."""
    corr = json.loads((CLOUD / "correspondance.json").read_text(encoding="utf-8"))
    done = _done_ids(Path(out))
    man = read_manifest(Path("data/media"))
    added, skipped, unknown = 0, 0, 0
    with Path(out).open("a", encoding="utf-8") as f:
        for line in Path(path).open(encoding="utf-8"):
            r = json.loads(line)
            mid = corr.get(r.pop("anon", None))
            if mid is None:
                unknown += 1
                continue
            if mid in done:
                skipped += 1
                continue
            rec = {"media_id": mid, "kind": "video", "path": man.get(mid, {}).get("path"), **r,
                   "machine": "cloud", "at": r.get("at") or datetime.now(timezone.utc).isoformat()}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            done.add(mid)
            added += 1
    left = [m for m in corr.values() if m not in done]
    if not left and CONFIES.exists():
        CONFIES.unlink()                    # tout est rentré : la passe locale n'a plus rien à sauter
    return {"ajoutes": added, "deja_faits": skipped, "inconnus": unknown, "manquants": len(left)}


NOTEBOOK_CODE = [
    "# 1) Exécution → Modifier le type d'exécution → GPU (T4). Puis exécuter les cellules une par une.\n"
    f"!pip -q install faster-whisper=={FASTER_WHISPER} ctranslate2=={CTRANSLATE2} av\n",
    "# 2) Envoyer les kit_voix_N.zip par le panneau « Fichiers » à gauche (icône dossier → icône d'envoi) :\n"
    "#    l'envoi continue même pendant que la cellule 3 tourne. Exécuter cette cellule dès que le 1er zip\n"
    "#    est arrivé, puis la cellule 3 ; quand d'autres zips arrivent : relancer 2 puis 3 (rien n'est refait).\n"
    "import os, glob, zipfile\n"
    "os.makedirs('kit', exist_ok=True)\n"
    "zips = sorted(glob.glob('kit_voix_*.zip'))\n"
    "if not zips:\n"
    "    print('Aucun zip trouvé : les envoyer par le panneau Fichiers (Kaggle : jeu de données privé copié ici)')\n"
    "for z in zips:\n"
    "    try:\n"
    "        zipfile.ZipFile(z).extractall('kit')\n"
    "    except zipfile.BadZipFile:\n"
    "        print(z, ': envoi pas encore terminé, relancer plus tard')\n"
    "print(len([f for f in os.listdir('kit') if f.endswith('.flac')]), 'pistes son prêtes')\n",
    "# 3) Transcription : MÊMES réglages que sur la machine du projet (moitrack/media/extract.py).\n"
    "import io, json, time, av, numpy as np\n"
    "from datetime import datetime, timezone\n"
    "from faster_whisper import WhisperModel\n"
    "def flac_to_pcm(path):  # FLAC sans perte -> entiers 16 bits identiques à ceux décodés sur la machine du projet\n"
    "    with av.open(path) as c:\n"
    "        return np.concatenate([fr.to_ndarray().reshape(-1) for fr in c.decode(audio=0)]).astype(np.int16)\n"
    "if 'model' not in globals():\n"
    "    model = WhisperModel('large-v3', device='cuda', compute_type='int8')\n"
    "done = set()\n"
    "if os.path.exists('resultats_voix.jsonl'):\n"
    "    done = {json.loads(l)['anon'] for l in open('resultats_voix.jsonl')}\n"
    "names = sorted(f[:-5] for f in os.listdir('kit') if f.endswith('.flac'))\n"
    "with open('resultats_voix.jsonl', 'a') as out:\n"
    "    for i, a in enumerate(names):\n"
    "        if a in done:\n"
    "            continue\n"
    "        t0 = time.perf_counter()\n"
    "        audio = flac_to_pcm(f'kit/{a}.flac').astype(np.float32) / 32768.0\n"
    "        segs, info = model.transcribe(audio, vad_filter=True, beam_size=5)\n"
    "        segs = [{'t0': round(s.start, 1), 't1': round(s.end, 1), 'text': s.text.strip(),\n"
    "                 'confiance': round(float(np.exp(s.avg_logprob)), 3)} for s in segs]\n"
    "        rec = {'anon': a, 'audio': True, 'duree_audio_s': round(len(audio) / 16000, 1),\n"
    "               'langue': info.language, 'langue_proba': round(float(info.language_probability), 3),\n"
    "               'segments': segs, 'transcript': ' '.join(s['text'] for s in segs),\n"
    "               'secondes': round(time.perf_counter() - t0, 2), 'at': datetime.now(timezone.utc).isoformat()}\n"
    "        out.write(json.dumps(rec, ensure_ascii=False) + '\\n'); out.flush()\n"
    "        if i % 20 == 0:\n"
    "            print(i, '/', len(names), flush=True)\n"
    "print('terminé')\n",
    "# 4) Récupérer resultats_voix.jsonl et le déposer dans data/cloud/ du projet.\n"
    "#    (Si la session s'arrête : relancer les cellules 1 à 3, le travail déjà fait est gardé.)\n"
    "try:\n"
    "    from google.colab import files\n"
    "    files.download('resultats_voix.jsonl')\n"
    "except ImportError:\n"
    "    print('Kaggle : télécharger resultats_voix.jsonl depuis le panneau Output')\n",
]


def write_notebook(path: Path) -> None:
    nb = {"nbformat": 4, "nbformat_minor": 5,
          "metadata": {"accelerator": "GPU", "kernelspec": {"name": "python3", "display_name": "Python 3"}},
          "cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                     "source": src.splitlines(keepends=True)} for src in NOTEBOOK_CODE]}
    path.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("exporter")
    e.add_argument("--part", type=float, default=1.0, help="part des vidéos restantes confiée au cloud")
    e.add_argument("--plateforme", default="telegram")
    i = sub.add_parser("importer")
    i.add_argument("resultats")
    a = ap.parse_args()
    if a.cmd == "exporter":
        print(json.dumps(export(a.part, platform=a.plateforme), ensure_ascii=False, indent=1))
    else:
        print(json.dumps(import_results(a.resultats), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
