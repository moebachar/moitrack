"""Lien et QR code du jury : un seul lien, un seul QR, valables à chaque lancement de la plateforme.

    .venv\\Scripts\\python plateforme\\qr_jury.py            crée la clé si besoin, puis le QR (rien n'est écrasé)
    .venv\\Scripts\\python plateforme\\qr_jury.py --nouveau  nouvelle clé : l'ancien lien et l'ancien QR ne marchent plus

La clé et le domaine sont gardés dans plateforme/demo.local ; le QR dans plateforme/qr_jury.png et .svg.
Ces fichiers contiennent la clé d'accès : ils restent hors de git (plateforme/.gitignore).
"""
from __future__ import annotations

import argparse
import json
import secrets
from pathlib import Path

import segno

ICI = Path(__file__).resolve().parent
CONF = ICI / "demo.local"
DOMAINE = "estrogen-stargazer-mangle.ngrok-free.dev"


def conf(nouveau: bool = False) -> dict:
    d = json.loads(CONF.read_text(encoding="utf-8-sig")) if CONF.exists() else {}
    if nouveau or len(d.get("code") or "") < 8:
        d["code"] = secrets.token_urlsafe(12)       # clé aléatoire, impossible à deviner
    d["domaine"] = (d.get("domaine") or DOMAINE).replace("https://", "").replace("http://", "").strip("/")
    CONF.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def lien(d: dict) -> str:
    return f"https://{d['domaine']}/?cle={d['code']}"


def qr(url: str, refaire: bool = False) -> Path:
    png, svg = ICI / "qr_jury.png", ICI / "qr_jury.svg"
    marque = ICI / "qr_jury.lien"
    if refaire or not png.exists() or not marque.exists() or marque.read_text(encoding="utf-8") != url:
        q = segno.make(url, error="m")
        q.save(png, scale=16, border=4, dark="#000091")
        q.save(svg, scale=16, border=4, dark="#000091")
        marque.write_text(url, encoding="utf-8")
    return png


def principal() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nouveau", action="store_true", help="nouvelle clé (invalide l'ancien lien et l'ancien QR)")
    a = ap.parse_args()
    d = conf(a.nouveau)
    url = lien(d)
    png = qr(url, a.nouveau)
    print(json.dumps({"lien": url, "qr": str(png), "domaine": d["domaine"], "code": d["code"]}, ensure_ascii=False))


if __name__ == "__main__":
    principal()
