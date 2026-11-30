"""Correspondance avec des indicateurs publiés (domaines, comptes) d'un MOI connu.

Exemple : signatures/storm1516_iocs.yaml, extrait des annexes du rapport VIGINUM (mai 2025)
et complété par le Gnida Project. Une correspondance est un indice fort, pas une preuve :
un compte légitime peut partager un lien pour le dénoncer.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml


def load_iocs(path: str | Path) -> dict:
    y = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    domains = {}
    for key, label in (("domaines_copycop", "site du réseau CopyCop"),
                       ("medias_blanchiment", "média utilisé pour blanchir des récits"),
                       ("canaux_sites", "site d'amplification connu")):
        for d in y.get(key) or []:
            domains[d.lower()] = label
    for d in (y.get("complements_gnida_project") or {}).get("domaines", []):
        domains.setdefault(d.lower(), "site de diffusion cité par le Gnida Project")
    handles = {a.split("/")[-1].lower() for a in y.get("canaux_comptes") or []}
    handles |= {h.lstrip("@").lower() for h in y.get("handles_cites_dans_le_rapport") or []}
    return {"moi": y["moi"], "source": y["source"], "domains": domains, "handles": handles}


def _match_domain(host: str, domains: dict) -> str | None:
    # correspond au domaine exact ou à un sous-domaine (ex. fr.site.com → site.com)
    parts = host.split(".")
    for i in range(len(parts) - 1):
        cand = ".".join(parts[i:])
        if cand in domains:
            return cand
    return None


def match(posts: pd.DataFrame, accounts: pd.DataFrame, iocs: dict) -> pd.DataFrame:
    """Une ligne par correspondance : compte, post, indicateur, type."""
    rows = []
    for _, p in posts.iterrows():
        for host in p.get("link_domains") or []:
            d = _match_domain(host, iocs["domains"])
            if d:
                rows.append({"author_did": p["author_did"], "author_handle": p["author_handle"],
                             "post_uri": p["uri"], "created_at": p["created_at"],
                             "indicateur": d, "type": iocs["domains"][d], "moi": iocs["moi"]})
    for _, a in accounts.iterrows():
        local = str(a["handle"] or "").split(".")[0].lower()
        if local in iocs["handles"]:
            rows.append({"author_did": a["did"], "author_handle": a["handle"], "post_uri": None,
                         "created_at": None, "indicateur": local,
                         "type": "même pseudo qu'un compte cité par VIGINUM (à vérifier : homonymie possible)",
                         "moi": iocs["moi"]})
    return pd.DataFrame(rows, columns=["author_did", "author_handle", "post_uri", "created_at",
                                       "indicateur", "type", "moi"])
