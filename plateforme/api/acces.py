"""Accès par le lien public (tunnel ngrok ou Cloudflare) : code d'accès demandé une fois, et lecture seule.

Un tunnel transmet chaque requête avec des en-têtes de relais (X-Forwarded-For, Cf-Connecting-Ip…) et l'adresse
publique dans « Host » : c'est ainsi qu'on distingue un visiteur venu d'internet (le jury) de l'équipe sur cette
machine (http://localhost:8600), qui n'est pas concernée.

    MOITRACK_CODE_ACCES=<code>        code demandé aux visiteurs du lien public (sans lui, le lien public est refusé)
    MOITRACK_ECRITURE_PUBLIQUE=1      autoriser les visiteurs à donner des avis (désactivé par défaut)
"""
from __future__ import annotations

import contextvars
import hashlib
import hmac
import html
import os

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

CODE = os.environ.get("MOITRACK_CODE_ACCES", "").strip()
ECRITURE_PUBLIQUE = os.environ.get("MOITRACK_ECRITURE_PUBLIQUE") == "1"
COOKIE = "moitrack_acces"
EXTERNE: contextvars.ContextVar[bool] = contextvars.ContextVar("externe", default=False)


def _jeton() -> str:
    return hashlib.sha256(("moitrack|" + CODE).encode()).hexdigest()


LOCAUX = {"127.0.0.1", "localhost", "[::1]"}


def externe(request: Request) -> bool:
    """Vrai pour un visiteur venu par un tunnel (ngrok, Cloudflare) : en-têtes de relais, ou adresse publique dans
    « Host ». Le serveur n'écoute que sur 127.0.0.1 : sans tunnel, seule cette machine peut l'atteindre."""
    h = request.headers
    if "cf-connecting-ip" in h or "x-forwarded-for" in h or "ngrok-trace-id" in h:
        return True
    hote = (h.get("host") or "").rsplit(":", 1)[0].lower()
    return hote not in LOCAUX


def lecture_seule() -> bool:
    return EXTERNE.get() and not ECRITURE_PUBLIQUE


PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NOXI — accès</title><link rel="icon" type="image/svg+xml" href="/noxi-icone-couleur.svg"><style>
body{{margin:0;font-family:"Public Sans",Arial,sans-serif;color:#161616;background:#F4F5FD}}
main{{max-width:440px;margin:12vh auto 0;padding:32px 28px;background:#fff;border:1px solid #DDDDDD;box-shadow:inset 0 -4px 0 #1F2D8F}}
h1{{margin:0 0 8px;font-size:28px}} p{{margin:0 0 20px;color:#3A3A3A;line-height:1.5}}
label{{display:block;margin-bottom:8px;font-size:16px}}
input{{box-sizing:border-box;width:100%;height:44px;padding:0 14px;border:0;border-radius:4px 4px 0 0;background:#EEEEEE;
box-shadow:inset 0 -2px 0 #3A3A3A;font:inherit;font-size:17px}} input:focus{{outline:2px solid #0A76F6;box-shadow:inset 0 -2px 0 #1F2D8F}}
button{{margin-top:20px;width:100%;min-height:44px;border:0;background:#1F2D8F;color:#fff;font:inherit;font-size:16px;font-weight:500;cursor:pointer}}
button:hover{{background:#161F66}} .err{{margin:12px 0 0;color:#A33A00;font-weight:700}} .logo{{display:flex;align-items:center;gap:12px;margin-bottom:24px;font-size:22px;font-weight:700}}
</style></head><body><main>
<div class="logo"><img src="/noxi-logo-couleur.svg" alt="NOXI" style="height:40px;width:auto;display:block"></div>
<h1>Accès à la démonstration</h1>
<p>Saisissez le code d'accès qui vous a été communiqué. La consultation se fait en lecture seule.</p>
<form method="post" action="/acces"><label for="code">Code d'accès</label>
<input id="code" name="code" type="password" autocomplete="current-password" autofocus required>
<input type="hidden" name="suite" value="{suite}">{erreur}<button type="submit">Entrer</button></form>
</main></body></html>"""


def page_acces(suite: str = "/", erreur: bool = False) -> HTMLResponse:
    return HTMLResponse(PAGE.format(suite=html.escape(suite, quote=True),
                                    erreur='<p class="err" role="alert">Code incorrect.</p>' if erreur else ""),
                        status_code=401 if erreur else 200)


def bon_code(code: str) -> bool:
    """Tolérant : majuscules/minuscules, espaces et guillemets autour du code ignorés."""
    propre = lambda x: x.strip().strip("\"'").strip().casefold()
    return bool(CODE) and hmac.compare_digest(propre(code).encode(), propre(CODE).encode())


def installer(app) -> None:
    @app.middleware("http")
    async def controle(request: Request, suivant):
        ext = externe(request)
        EXTERNE.set(ext)
        chemin = request.url.path
        # la page de code et les fichiers du logo NOXI restent visibles avant la saisie du code
        if ext and chemin != "/acces" and not (chemin.startswith("/noxi-") and chemin.endswith(".svg")):
            if not CODE:
                return JSONResponse({"detail": "Accès public désactivé (aucun code d'accès configuré)."}, status_code=403)
            # lien magique (QR code du jury) : ?cle=<code> ouvre l'accès sans rien taper, puis la clé disparaît de l'adresse
            cle = request.query_params.get("cle")
            if cle is not None and not chemin.startswith("/api/"):
                if bon_code(cle):
                    r = RedirectResponse(chemin, status_code=303)
                    r.set_cookie(COOKIE, _jeton(), httponly=True, secure=True, samesite="lax", max_age=30 * 86400)
                    return r
                return page_acces(chemin, erreur=True)
            if not hmac.compare_digest(request.cookies.get(COOKIE, ""), _jeton()):
                if chemin.startswith("/api/"):
                    return JSONResponse({"detail": "Code d'accès requis."}, status_code=401)
                return RedirectResponse("/acces?suite=" + chemin, status_code=303)
        return await suivant(request)

    @app.get("/acces", include_in_schema=False)
    def acces_formulaire(suite: str = "/"):
        return page_acces(suite if suite.startswith("/") else "/")

    @app.post("/acces", include_in_schema=False)
    async def acces_envoi(request: Request):
        form = await request.form()
        code, suite = str(form.get("code", "")), str(form.get("suite", "/"))
        if not suite.startswith("/") or suite.startswith("//"):
            suite = "/"
        if not bon_code(code):
            return page_acces(suite, erreur=True)
        r = RedirectResponse(suite, status_code=303)
        r.set_cookie(COOKIE, _jeton(), httponly=True, secure=True, samesite="lax", max_age=30 * 86400)
        return r
