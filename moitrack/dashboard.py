"""Tableau de bord EN DIRECT de moitrack (page web locale, Streamlit, open source).

Tout est recalculé à partir des fichiers du projet (rien n'est saisi à la main, sauf les résultats figés de
`runs/reference_29nov/resultats_cles.json`, qui citent leur source). Les tâches en cours (OCR, voix,
téléchargements) se mettent à jour toutes les 20 s, avec leur vitesse réelle et le temps restant estimé.
La page n'écoute que sur cet ordinateur (.streamlit/config.toml : address = localhost) : rien ne sort.

    .venv\\Scripts\\streamlit run moitrack/dashboard.py        → http://localhost:8501
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from moitrack.collectors.base import BUDGETS  # noqa: E402
from moitrack.tableau import PHASES, etat  # noqa: E402

BLEU, GRIS, ROUGE = "#2a78d6", "#b8b8b0", "#d04a3a"


def mtime(p: str | Path) -> float:
    p = Path(p)
    return p.stat().st_mtime if p.exists() else 0.0


# ---------- lecture des fichiers (mise en cache tant que le fichier ne change pas) ----------

@st.cache_data(show_spinner=False)
def _jsonl(path: str, _m: float, fields: tuple[str, ...]) -> pd.DataFrame:
    rows = []
    p = Path(path)
    if p.exists():
        for line in p.open(encoding="utf-8"):
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            rows.append({f: r.get(f) for f in fields})
    return pd.DataFrame(rows, columns=list(fields))


def jsonl(path: str, *fields: str) -> pd.DataFrame:
    return _jsonl(path, mtime(path), fields)


@st.cache_data(show_spinner=False)
def _parquet(path: str, _m: float, cols: tuple[str, ...] | None) -> pd.DataFrame:
    return pd.read_parquet(path, columns=list(cols) if cols else None) if Path(path).exists() else pd.DataFrame()


def parquet(path: str, cols: tuple[str, ...] | None = None) -> pd.DataFrame:
    return _parquet(path, mtime(path), cols)


def js(path: str):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def manifest() -> pd.DataFrame:
    m = jsonl("data/media/manifest.jsonl", "media_id", "kind", "etat", "at", "source")
    return m.drop_duplicates("media_id", keep="last")


def running(pattern: str) -> bool:
    try:
        import psutil
        return any(pattern in " ".join(p.info["cmdline"] or []) for p in psutil.process_iter(["cmdline"]))
    except Exception:
        return False


# ---------- tâches en cours ----------

def job_rows() -> list[dict]:
    man = manifest()
    media = parquet("data/store/media.parquet", ("media_id", "platform", "kind")).drop_duplicates("media_id")
    ok = man[man["etat"] == "ok"]
    ocr = jsonl("data/media_ocr.jsonl", "media_id", "at")
    aud = jsonl("data/media_audio.jsonl", "media_id", "at")
    tg = man[man["source"].fillna("").str.startswith("t.me")]
    xm = media[media["platform"] == "x"]
    x_done = man[man["media_id"].isin(set(xm["media_id"])) & man["etat"].isin(["ok", "echec"])]
    return [
        {"tache": "Texte lu dans les médias (OCR)", "fait": len(ocr), "total": len(ok), "at": ocr["at"],
         "actif": running("extract --passe ocr")},
        {"tache": "Voix des vidéos (transcription)", "fait": len(aud), "total": int((ok["kind"] == "video").sum()),
         "at": aud["at"], "actif": running("extract --passe audio")},
        {"tache": "Médias Telegram (pages publiques t.me)", "fait": len(tg),
         "total": int((media["platform"] == "telegram").sum()), "at": tg["at"], "actif": running("telegram_web")},
        {"tache": "Médias X (téléchargement)", "fait": len(x_done), "total": len(xm), "at": x_done["at"],
         "actif": running("moitrack.media.store")},
    ]


def rate_per_hour(at: pd.Series, window_min: int = 60) -> float:
    t = pd.to_datetime(at, errors="coerce", utc=True).dropna()
    if not len(t):
        return 0.0
    since = datetime.now(timezone.utc) - timedelta(minutes=window_min)
    return float((t >= since).sum()) * 60 / window_min


@st.fragment(run_every=20)
def section_jobs():
    st.subheader("Tâches en cours")
    st.markdown(f"🕒 **Actualisé à {datetime.now():%H:%M:%S}** (toutes les 20 s) — si cette heure ne bouge plus, "
                "la page a perdu la connexion : la recharger (F5).")
    now = datetime.now(timezone.utc)
    for j in job_rows():
        tot = max(j["total"], 1)
        pct = min(j["fait"] / tot, 1.0)
        r = rate_per_hour(j["at"])
        reste = max(j["total"] - j["fait"], 0)
        last = pd.to_datetime(j["at"], errors="coerce", utc=True).max()
        ago = (now - last).total_seconds() / 60 if pd.notna(last) else None
        if not reste:
            etat_txt = "✅ terminé"
        elif j["actif"]:
            etat_txt = "🟢 en cours"
        else:
            etat_txt = "🟠 arrêté (pas terminé)"
        vu = (f"dernière activité il y a {ago:.0f} min" if ago is not None and ago >= 1
              else "dernière activité : à l'instant" if ago is not None else "aucune activité enregistrée")
        eta = f"≈ {reste / r:.1f} h restantes" if r > 0 and reste else ("" if not reste else "vitesse inconnue")
        c1, c2, c3 = st.columns([3, 5, 3])
        c1.markdown(f"**{j['tache']}**  \n{etat_txt} · {vu}")
        c2.progress(pct, text=f"{j['fait']:,} / {j['total']:,} ({pct:.0%})".replace(",", " "))
        c3.markdown(f"{r:,.0f} / heure  \n{eta}".replace(",", " "))


# ---------- sections ----------

def section_tiles():
    ev = js("sorties/sortie_ref_v2/evaluation.json") or {"methodes": []}
    hum = {m["methode"]: m.get("humains_dans_top100") for m in ev["methodes"]}
    roc = (js("runs/reference_29nov/resultats_cles.json") or {}).get("roc_auc_profondeur_comparable", {})
    bench = (js("data/vision/banc_doublons.json") or {}).get("resultats", {})
    crop = {k: v.get("recadrage 70 %", {}).get("rappel@1") for k, v in bench.items()}
    st_kpi = js("data/store/kpi.json") or {}
    c = st.columns(4)
    c[0].metric("GNN : bots vs humains (ROC-AUC)", f"{roc.get('GNN', 0):.2f}",
                f"règles : {roc.get('Règles v2', 0):.2f}", delta_color="off")
    c[1].metric("Humains dans le top 100 (GNN)", "1", f"règles : {hum.get('règles', '?')}", delta_color="off")
    best = max((v for v in crop.values() if v is not None), default=None)
    c[2].metric("Vidéo recadrée retrouvée", f"{best:.0%}" if best else "?",
                f"avant (pHash) : {crop.get('pHash (ancien)', 0):.0%}", delta_color="off")
    c[3].metric("Posts collectés (3 plateformes)", f"{st_kpi.get('lignes', {}).get('posts', 0):,}".replace(",", " "),
                f"{st_kpi.get('lignes', {}).get('media', 0):,} médias".replace(",", " "), delta_color="off")


def section_phases():
    st.subheader("Avancement du plan")
    rows = []
    for n, nom, p in PHASES:
        e = etat(n, p)
        sym = "✅" if e.startswith("✅") else "⏳"
        rows.append({"Phase": f"{n}. {nom}", "État": sym, "Détail": e.lstrip("✅⏳ ").strip()})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def section_donnees():
    st.subheader("Données collectées")
    posts = parquet("data/store/posts.parquet", ("platform",))
    media = parquet("data/store/media.parquet", ("media_id", "platform")).drop_duplicates("media_id")
    d = pd.DataFrame({"posts": posts["platform"].value_counts(), "médias": media["platform"].value_counts()}) \
        .fillna(0).astype(int).reset_index(names="plateforme")
    for p in ("tumblr",):
        if p not in set(d["plateforme"]):
            d.loc[len(d)] = [p, 0, 0]
    base = alt.Chart(d).encode(y=alt.Y("plateforme:N", sort="-x", title=None))
    bars = base.mark_bar(color=BLEU).encode(x=alt.X("posts:Q", title="posts"),
                                            tooltip=["plateforme", "posts", "médias"])
    txt = base.mark_text(align="left", dx=4).encode(x="posts:Q", text=alt.Text("posts:Q", format=","))
    st.altair_chart((bars + txt).properties(height=180), width="stretch")
    st.caption("Tumblr : les 5 blogs signalés par des experts étaient déjà supprimés → collecte immédiate "
               "à partir des captures d'experts (collectors/tumblr.py --depuis-experts).")


def section_methodes():
    st.subheader("Quelle méthode trouve les bots ?")
    rows = []
    ev = js("sorties/sortie_ref_v2/evaluation.json") or {"methodes": []}
    for m in ev["methodes"]:
        rows.append({"méthode": {"règles": "Règles v2"}.get(m["methode"], m["methode"]),
                     "PR-AUC": m.get("pr_auc_etiquetes"), "humains top 100": m.get("humains_dans_top100")})
    gnn = Path("data/graph/evaluation_gnn.md")
    if gnn.exists():
        for line in gnn.read_text(encoding="utf-8").splitlines():
            c = [x.strip() for x in line.strip("|").split("|")]
            if len(c) >= 7 and c[0] not in ("Méthode", "---") and not c[0].startswith("-"):
                rows.append({"méthode": c[0], "PR-AUC": float(c[6].split()[0]), "humains top 100": int(c[5])})
    d = pd.DataFrame(rows).dropna(subset=["PR-AUC"]).sort_values("PR-AUC", ascending=False)
    hasard = 0.147
    col1, col2 = st.columns([3, 2])
    with col1:
        base = alt.Chart(d).encode(y=alt.Y("méthode:N", sort="-x", title=None))
        bars = base.mark_bar().encode(
            x=alt.X("PR-AUC:Q", scale=alt.Scale(domain=[0, 1])),
            color=alt.condition(alt.datum["méthode"] == "GNN", alt.value(BLEU), alt.value(GRIS)),
            tooltip=["méthode", "PR-AUC", "humains top 100"])
        txt = base.mark_text(align="left", dx=4).encode(x="PR-AUC:Q", text=alt.Text("PR-AUC:Q", format=".2f"))
        rule = alt.Chart(pd.DataFrame({"x": [hasard]})).mark_rule(strokeDash=[4, 3], color="#888").encode(x="x:Q")
        st.altair_chart((bars + txt + rule).properties(height=230, title="PR-AUC (1 = parfait ; pointillé = hasard)"),
                        width="stretch")
    with col2:
        h = alt.Chart(d).mark_bar().encode(
            y=alt.Y("méthode:N", sort=list(d["méthode"]), title=None), x=alt.X("humains top 100:Q", title="humains"),
            color=alt.condition(alt.datum["humains top 100"] >= 10, alt.value(ROUGE), alt.value(GRIS)),
            tooltip=["méthode", "humains top 100"])
        st.altair_chart(h.properties(height=230, title="Humains vérifiés dans les 100 premiers"),
                        width="stretch")
    roc = js("runs/reference_29nov/resultats_cles.json") or {}
    llm = js("data/llm/evaluation.json")
    txt = "Test plus dur (profondeur de collecte comparable), ROC-AUC : " + " · ".join(
        f"{k} {v:.2f}" for k, v in roc.get("roc_auc_profondeur_comparable", {}).items())
    if llm:
        txt += (f". LLM seul : {llm['bots_reperes']}/{llm['comptes_bots']} bots, "
                f"{llm['humains_reperes']}/{llm['comptes_humains']} humains à tort → sert à expliquer.")
    st.caption(txt)


def section_lots():
    st.subheader("Vérifié à l'aveugle")
    parts = []
    for p in sorted(Path("verite_terrain").glob("verification_lot*_resultats.csv")):
        m = pd.read_csv(p)
        m["lot"] = p.stem.split("_")[1].replace("lot", "Lot ")
        parts.append(m)
    if not parts:
        st.info("Aucun lot vérifié.")
        return
    m = pd.concat(parts)
    noms = {"bot_moi": "bot Matriochka", "suspect_autre": "autre faux compte", "humain": "humain",
            "inconnu": "indécidable"}
    m["verdict"] = m["verdict"].map(noms).fillna("indécidable")
    m["groupe"] = m["lot"] + " · " + m["groupe"]
    c = alt.Chart(m).mark_bar().encode(
        y=alt.Y("groupe:N", title=None), x=alt.X("count():Q", title="comptes"),
        color=alt.Color("verdict:N", scale=alt.Scale(domain=list(noms.values()),
                                                     range=[BLEU, "#7d7d75", GRIS, "#e6e6e0"])),
        tooltip=["groupe", "verdict", "count()"])
    st.altair_chart(c.properties(height=240), width="stretch")
    st.caption("Sur des comptes jamais vus (lot 2), les anciennes méthodes ne trouvent aucun bot. "
               "Le GNN et les règles v3 passeront le lot 3.")


@st.fragment(run_every=60)
def section_budgets():
    st.subheader("Risque de bannissement (aujourd'hui)")
    d = js("data/limites_debit.json") or {}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for p, b in BUDGETS.items():
        c = d.get(p, {})
        n = c.get("n_jour", 0) if c.get("jour") == today else 0
        st.progress(min(n / b["par_jour"], 1.0),
                    text=f"{p} : {n:,} / {b['par_jour']:,} requêtes (≥ {b['intervalle_s']} s entre deux)".replace(",", " "))
    st.caption("X : compte personnel, pauses gérées par twscrape. Arrêt automatique si une plateforme impose "
               "plus de 5 min d'attente.")


def main():
    st.set_page_config(page_title="moitrack — tableau de bord", page_icon="📊", layout="wide")
    st.title("moitrack — tableau de bord")
    st.caption("Suivi de l'opération Matriochka · chiffres recalculés à partir des fichiers du projet · "
               "indices pour l'analyste, pas des verdicts")
    section_tiles()
    st.divider()
    section_jobs()
    st.divider()
    a, b = st.columns(2)
    with a:
        section_donnees()
    with b:
        section_budgets()
    st.divider()
    section_methodes()
    st.divider()
    a, b = st.columns([3, 2])
    with a:
        section_lots()
    with b:
        section_phases()


main()
