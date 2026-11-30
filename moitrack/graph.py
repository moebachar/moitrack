"""Graphe des comptes : qui répond à qui, qui cite qui, qui tague qui ; domaines partagés.

Nœuds  : comptes (score, rôle, cible, étiquette) et domaines de liens partagés par ≥ 2 comptes.
Arêtes : auteur → compte visé, avec le type (répond, cite, tague, lien) et le nombre d'occurrences.
Groupes suspects : comptes en alerte reliés entre eux (directement, ou en poussant le même post).
Communautés de Louvain : seulement pour la vue d'ensemble. Sorties : graphe.gexf (Gephi), graphe.html (vue interactive), groupes.csv.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import networkx as nx
import pandas as pd


def build(posts: pd.DataFrame, accounts: pd.DataFrame, result) -> nx.DiGraph:
    g = nx.DiGraph()
    acc = accounts.set_index("did")
    scored = result.accounts.set_index("did") if len(result.accounts) else pd.DataFrame()

    def node(did: str) -> None:
        if did in g or not isinstance(did, str):
            return
        a = acc.loc[did] if did in acc.index else None
        s = scored.loc[did] if did in scored.index else None
        label = a.get("label") if a is not None else None
        g.add_node(did, kind="compte",
                   handle=str(a["handle"]) if a is not None and pd.notna(a["handle"]) else did,
                   is_target=bool(a["is_target"]) if a is not None else False,
                   followers=int(a["followers"]) if a is not None and pd.notna(a["followers"]) else -1,
                   score=float(s["score"]) if s is not None else 0.0,
                   alerte=bool(s["alerte"]) if s is not None else False,
                   role=str(s["role"]) if s is not None else "",
                   regles=str(s["regles"]) if s is not None else "",
                   label=int(label) if label is not None and pd.notna(label) else -1)

    def edge(u: str, v: str, kind: str) -> None:
        if not isinstance(u, str) or not isinstance(v, str) or u == v:
            return
        node(u), node(v)
        d = g.get_edge_data(u, v)
        if d:
            d["weight"] += 1
            d["types"] = ",".join(sorted(set(d["types"].split(",")) | {kind}))
        else:
            g.add_edge(u, v, weight=1, types=kind)

    for p in posts.itertuples():
        a = p.author_did
        node(a)
        edge(a, p.reply_parent_author, "répond")
        edge(a, p.quote_author, "cite")
        for m in p.mentions if isinstance(p.mentions, list) else []:
            if m not in (p.reply_parent_author,):
                edge(a, m, "tague")

    # domaines partagés par au moins deux comptes
    dom_users: dict[str, set] = {}
    for p in posts.itertuples():
        for d in p.link_domains if isinstance(p.link_domains, list) else []:
            dom_users.setdefault(d, set()).add(p.author_did)
    for d, users in dom_users.items():
        if len(users) >= 2:
            g.add_node(f"dom:{d}", kind="domaine", handle=d, is_target=False, followers=-1, score=0.0,
                       alerte=False, role="domaine", regles="", label=-1)
            for u in users:
                edge(u, f"dom:{d}", "lien")
    return g


def communities(g: nx.DiGraph, seed: int = 42) -> None:
    """Communautés de Louvain (vue d'ensemble, couleur « groupe » dans le graphe). Les cibles sont
    retirées : sinon tout le monde est relié par les médias qu'il tague."""
    h = g.subgraph([n for n, d in g.nodes(data=True) if not d["is_target"]]).to_undirected()
    h = h.subgraph([n for n in h if h.degree(n) > 0])
    if h.number_of_nodes():
        for i, c in enumerate(nx.community.louvain_communities(h, seed=seed)):
            for n in c:
                g.nodes[n]["groupe"] = i


def suspect_groups(g: nx.DiGraph, posts: pd.DataFrame | None = None) -> pd.DataFrame:
    """Groupes suspects : comptes EN ALERTE reliés entre eux
      - directement : l'un répond à / cite / tague l'autre ;
      - ou parce qu'ils poussent LE MÊME POST précis (même post cité, ou réponses au même post),
        sauf si ce post appartient à une cible (répondre sous le post d'un média est une conversation
        normale, pas une coordination).
    Répondre à la même personne connue ne suffit pas (trop banal : cela reliait des comptes sans rapport).
    Un lecteur qui dément sous le post d'un bot n'est pas en alerte : il ne rejoint pas le groupe."""
    alert = {n for n, d in g.nodes(data=True) if d["alerte"]}
    h = nx.Graph()
    h.add_nodes_from(alert)
    for u, v in g.edges():
        if u in alert and v in alert:
            h.add_edge(u, v, raison="lien direct")
    if posts is not None and len(alert):
        targets = {n for n, d in g.nodes(data=True) if d.get("is_target")}
        pa = posts[posts["author_did"].isin(alert)]
        for col, owner in (("quote_uri", "quote_author"), ("reply_parent_uri", "reply_parent_author")):
            sub = pa[pa[col].notna() & ~pa[owner].isin(targets)]
            for uri, authors in sub.groupby(col)["author_did"]:
                authors = sorted(set(authors))
                for a, b in zip(authors, authors[1:]):
                    if not h.has_edge(a, b):
                        h.add_edge(a, b, raison=f"poussent le même post {uri}")
    rows = []
    for i, c in enumerate(sorted((c for c in nx.connected_components(h) if len(c) >= 2), key=len, reverse=True)):
        nodes = [g.nodes[n] for n in c]
        for n in c:
            g.nodes[n]["groupe_suspect"] = i
        reasons = sorted({d["raison"] for _, _, d in h.subgraph(c).edges(data=True)})
        rows.append({"groupe": i, "n_comptes": len(c), "n_alertes": len(c), "pourquoi": " ; ".join(reasons)[:300],
                     "n_etiquetes": sum(d["label"] == 1 for d in nodes),
                     "score_moyen": round(sum(d["score"] for d in nodes) / len(c), 3),
                     "comptes": ", ".join(sorted(d["handle"] for d in nodes))[:400], "suspect": True})
    return pd.DataFrame(rows, columns=["groupe", "n_comptes", "n_alertes", "n_etiquetes", "score_moyen",
                                       "comptes", "pourquoi", "suspect"])


HTML = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Graphe — __MOI__</title>
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<style>body{margin:0;font-family:system-ui,sans-serif}#g{position:absolute;inset:0 340px 0 0}
#side{position:absolute;top:0;right:0;width:320px;height:100%;overflow:auto;padding:10px;border-left:1px solid #ddd;font-size:13px}
.k{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}.m{color:#666}</style>
<div id="g"></div><div id="side"><b>Graphe des comptes — __MOI__</b>
<p class="m">Taille = score ; clic = détails ; double-clic = ouvrir le profil X.<br>
Vue réduite : __N__ nœuds affichés sur __M__ (comptes suspects, leurs voisins, leurs cibles). Graphe complet : graphe.gexf (Gephi).</p>
<p><span class="k" style="background:#c0392b"></span>en alerte · <span class="k" style="background:#2e86c1"></span>cible ·
<span class="k" style="background:#7d3c98"></span>domaine · <span class="k" style="background:#aab7b8"></span>autre<br>
contour noir épais = compte étiqueté par une source (VIGINUM, expert)</p>
<div id="info" class="m">Clique sur un nœud.</div></div>
<script>
const data = __DATA__;
const color = n => n.kind === "domaine" ? "#7d3c98" : n.is_target ? "#2e86c1" : n.alerte ? "#c0392b" : "#aab7b8";
const nodes = new vis.DataSet(data.nodes.map(n => ({id: n.id, label: n.handle, value: 1 + 20 * n.score + (n.is_target ? 4 : 0),
  color: {background: color(n), border: n.label === 1 ? "#000" : color(n)}, borderWidth: n.label === 1 ? 4 : 1,
  font: {size: n.alerte || n.label === 1 || n.is_target ? 14 : 0}, raw: n})));
const edges = new vis.DataSet(data.edges.map(e => ({from: e.source, to: e.target, value: e.weight, arrows: "to",
  title: e.types + " ×" + e.weight, color: {color: e.types.includes("tague") ? "#e59866" : "#b2babb", opacity: .6}})));
const net = new vis.Network(document.getElementById("g"), {nodes, edges},
  {physics: {solver: "forceAtlas2Based", stabilization: {iterations: 300}}, interaction: {hover: true}});
net.on("click", p => { if (!p.nodes.length) return; const n = nodes.get(p.nodes[0]).raw;
  document.getElementById("info").innerHTML = `<b>${n.handle}</b><br>rôle : ${n.role || "-"}<br>score : ${n.score}` +
  `<br>abonnés : ${n.followers < 0 ? "?" : n.followers}<br>groupe suspect : ${n.groupe_suspect ?? "-"}<br>signes : ${n.regles || "aucun"}` +
  (n.label === 1 ? "<br><b>étiqueté MOI par une source</b>" : ""); });
net.on("doubleClick", p => { if (p.nodes.length && !String(p.nodes[0]).startsWith("dom:"))
  window.open("https://x.com/" + nodes.get(p.nodes[0]).raw.handle, "_blank"); });
</script></html>"""


def view_subgraph(g: nx.DiGraph, max_nodes: int = 600, min_score: float = 0.3) -> nx.DiGraph:
    """Vue lisible dans un navigateur : comptes suspects (score ≥ min_score), étiquetés ou en groupe
    suspect, leurs voisins directs et les cibles qu'ils visent. Le fichier GEXF garde le graphe entier."""
    core = [n for n, d in g.nodes(data=True)
            if d.get("score", 0) >= min_score or d.get("label") == 1 or "groupe_suspect" in d]
    core = sorted(core, key=lambda n: -g.nodes[n].get("score", 0))[:max_nodes // 3]
    keep = set(core)
    for n in core:
        nb = sorted(set(g.predecessors(n)) | set(g.successors(n)), key=lambda m: -g.nodes[m].get("score", 0))
        for m in nb[:15]:
            if len(keep) >= max_nodes:
                break
            keep.add(m)
    return g.subgraph(keep)


def write(g: nx.DiGraph, out_dir: str | Path, moi: str, posts: pd.DataFrame | None = None) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    communities(g)
    groups = suspect_groups(g, posts)
    groups.to_csv(out / "groupes.csv", index=False)
    clean = nx.DiGraph()
    clean.add_nodes_from((n, {k: v for k, v in d.items() if v is not None}) for n, d in g.nodes(data=True))
    clean.add_edges_from(g.edges(data=True))
    nx.write_gexf(clean, out / "graphe.gexf")
    view = view_subgraph(g)
    data = {"nodes": [{"id": n, **d} for n, d in view.nodes(data=True)],
            "edges": [{"source": u, "target": v, **d} for u, v, d in view.edges(data=True)]}
    (out / "graphe.html").write_text(
        HTML.replace("__MOI__", moi).replace("__N__", str(view.number_of_nodes()))
        .replace("__M__", str(g.number_of_nodes())).replace("__DATA__", json.dumps(data, ensure_ascii=False)), encoding="utf-8")
    kinds = Counter(d["kind"] for _, d in g.nodes(data=True))
    return {"n_comptes": kinds.get("compte", 0), "n_domaines": kinds.get("domaine", 0),
            "n_liens": g.number_of_edges(), "groupes": groups}
