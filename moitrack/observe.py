"""Tableau de bord du pipeline : KPI par étape, flux entre étapes, traçabilité de vrais éléments.

Chaque passage crée `runs/<horodatage>_<nom>/` avec :
  - `<étape>/kpi.json`    : indicateurs de l'étape (entrées, sorties, couverture, durée, erreurs) ;
  - `tracage.json`        : ce que devient chaque « traceur » (un vrai post ou compte suivi de la source
                            au rapport, ex. le post de @AbdoPeace9) à chaque étape ;
  - `kpi_pipeline.md`     : le récapitulatif lisible (tableau des étapes + flux + traçabilité).

Les traceurs sont listés dans `verite_terrain/traceurs.csv` (colonnes : id, description), où id est
l'adresse d'un post (https://x.com/i/status/…) ou l'identifiant d'un compte (x:…).
"""
from __future__ import annotations

import csv
import json
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import numpy as np


def _clean(v):
    """Rend une valeur sérialisable en JSON (types numpy, ensembles, dates…)."""
    if isinstance(v, dict):
        return {str(k): _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set)):
        return [_clean(x) for x in v]
    if isinstance(v, np.generic):
        return v.item()
    if isinstance(v, float) and v != v:  # NaN
        return None
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    return str(v)


class Stage:
    def __init__(self, name: str):
        self.name = name
        self.kpis: dict = {}
        self.flow: dict = {}
        self.traces: dict = {}
        self.errors: list[str] = []
        self.seconds = 0.0

    def kpi(self, **kw) -> None:
        self.kpis.update(kw)

    def flux(self, entree: int | None, sortie: int | None, unite: str, note: str = "") -> None:
        """Ce qui entre et ce qui sort de l'étape (les pertes se voient ici)."""
        self.flow = {"entree": entree, "sortie": sortie, "unite": unite, "note": note,
                     "taux": round(sortie / entree, 3) if entree and sortie is not None else None}

    def trace(self, item_id: str, **info) -> None:
        self.traces[item_id] = info

    def error(self, msg: str) -> None:
        self.errors.append(msg)


class Run:
    def __init__(self, name: str, root: str | Path = "runs", tracers: str | Path | None = "verite_terrain/traceurs.csv"):
        self.id = f"{datetime.now():%Y%m%d_%H%M%S}_{name}"
        self.dir = Path(root) / self.id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.stages: list[Stage] = []
        self.tracers: dict[str, str] = {}
        if tracers and Path(tracers).exists():
            with open(tracers, encoding="utf-8") as f:
                self.tracers = {r["id"]: r["description"] for r in csv.DictReader(f)}

    @contextmanager
    def stage(self, name: str):
        st = Stage(name)
        t0 = time.perf_counter()
        try:
            yield st
        except Exception as ex:
            st.error(f"{type(ex).__name__}: {ex}")
            raise
        finally:
            st.seconds = round(time.perf_counter() - t0, 2)
            self.stages.append(st)
            d = self.dir / f"{len(self.stages):02d}_{name}"
            d.mkdir(exist_ok=True)
            (d / "kpi.json").write_text(json.dumps(_clean({
                "etape": name, "duree_s": st.seconds, "flux": st.flow, "kpi": st.kpis,
                "erreurs": st.errors, "tracage": st.traces}), indent=2, ensure_ascii=False), encoding="utf-8")
            self.write_summary()

    def write_summary(self) -> Path:
        lines = [f"# Tableau de bord du passage `{self.id}`", "",
                 "## Étapes et flux", "",
                 "| # | Étape | Entrée | Sortie | Taux | Durée | Erreurs | KPI principaux |", "|---|---|---|---|---|---|---|---|"]
        for i, st in enumerate(self.stages, 1):
            f = st.flow
            ent = f"{f.get('entree')} {f.get('unite', '')}" if f else "—"
            sor = f"{f.get('sortie')} {f.get('unite', '')}" if f else "—"
            main = " ; ".join(f"{k} = {v}" for k, v in list(st.kpis.items())[:6] if not isinstance(v, (dict, list)))
            lines.append(f"| {i} | {st.name} | {ent} | {sor} | {f.get('taux', '—') if f else '—'} | {st.seconds} s | "
                         f"{len(st.errors)} | {main} |")
        if self.tracers:
            lines += ["", "## Traçabilité : ce que deviennent de vrais éléments, étape par étape", ""]
            for tid, desc in self.tracers.items():
                lines += [f"### {desc}", f"`{tid}`", "", "| Étape | Ce qu'on voit |", "|---|---|"]
                for st in self.stages:
                    info = st.traces.get(tid)
                    txt = "; ".join(f"{k} : {v}" for k, v in info.items()) if info else "*(absent à cette étape)*"
                    lines.append(f"| {st.name} | {str(txt).replace('|', '/')[:300]} |")
                lines.append("")
        p = self.dir / "kpi_pipeline.md"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        (self.dir / "tracage.json").write_text(json.dumps(_clean(
            {tid: {st.name: st.traces.get(tid) for st in self.stages} for tid in self.tracers}),
            indent=2, ensure_ascii=False), encoding="utf-8")
        return p
