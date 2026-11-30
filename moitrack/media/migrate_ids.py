"""Migration des identifiants de médias vers la clé stable (schema.media_key), sans rien retélécharger.

Contexte (30 nov. 2026) : l'identifiant d'un média était calculé sur l'adresse de la VARIANTE vidéo ; le choix
de variante a changé (la plus légère → ≈ 480p) après le téléchargement : 2 422 vidéos avaient alors deux
identifiants, et leur texte lu ne se rattachait plus à leur post. La clé stable (numéro de la vidéo chez X)
règle la cause ; ce script réécrit les fichiers déjà produits avec les nouveaux identifiants.

Chaque fichier modifié est d'abord copié en `<fichier>.avant_migration`. Rejouable : un identifiant déjà
migré reste identique. À lancer quand l'extraction et les téléchargements sont ARRÊTÉS (ils écrivent dans
ces fichiers) ; ils reprennent ensuite là où ils étaient.

    python -m moitrack.media.migrate_ids
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd

from ..schema import media_id

MANIFEST = Path("data/media/manifest.jsonl")
JSONL = [Path("data/media_ocr.jsonl"), Path("data/media_audio.jsonl")]
PARQUET = [Path("data/vision/keyframes.parquet")]


def mapping(manifest: Path = MANIFEST) -> dict[str, str]:
    out = {}
    for line in manifest.open(encoding="utf-8"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        old, url = r.get("media_id"), r.get("url")
        if old and url:
            out[old] = media_id(old.split(":", 1)[0], url)
    return out


def _backup(p: Path) -> None:
    b = p.with_name(p.name + ".avant_migration")
    if not b.exists():
        shutil.copy2(p, b)


def rewrite_jsonl(p: Path, m: dict[str, str]) -> dict:
    if not p.exists():
        return {"fichier": str(p), "absent": True}
    _backup(p)
    lines, changed, unknown = [], 0, 0
    for line in p.open(encoding="utf-8"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            lines.append(line.rstrip("\n"))
            continue
        old = r.get("media_id")
        new = m.get(old)
        if new is None:
            unknown += 1
        elif new != old:
            r["ancien_media_id"] = r.get("ancien_media_id") or old
            r["media_id"] = new
            changed += 1
        lines.append(json.dumps(r, ensure_ascii=False))
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(p)
    return {"fichier": str(p), "lignes": len(lines), "modifiees": changed, "sans_correspondance": unknown}


def rewrite_parquet(p: Path, m: dict[str, str]) -> dict:
    if not p.exists():
        return {"fichier": str(p), "absent": True}
    _backup(p)
    d = pd.read_parquet(p)
    new = d["media_id"].map(lambda x: m.get(x, x))
    n = int((new != d["media_id"]).sum())
    d["media_id"] = new
    d.to_parquet(p, index=False)
    return {"fichier": str(p), "lignes": len(d), "modifiees": n}


def run() -> list[dict]:
    m = mapping()
    stats = [{"identifiants_du_journal": len(m), "qui_changent": sum(1 for k, v in m.items() if k != v),
              "nouveaux_identifiants_distincts": len(set(m.values()))}]
    # le journal lui-même en dernier (c'est lui qui donne la correspondance)
    stats += [rewrite_jsonl(p, m) for p in JSONL] + [rewrite_parquet(p, m) for p in PARQUET]
    stats.append(rewrite_jsonl(MANIFEST, m))
    return stats


if __name__ == "__main__":
    for s in run():
        print(json.dumps(s, ensure_ascii=False))
