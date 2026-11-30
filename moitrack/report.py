"""Fiches expliquées pour l'analyste : une page HTML autonome."""
from __future__ import annotations

from pathlib import Path

from jinja2 import Template

TPL = Template("""<!doctype html><html lang="fr"><meta charset="utf-8">
<title>Suivi {{ moi }}</title>
<style>
body{font-family:system-ui,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#222}
h1{font-size:22px}h2{font-size:18px;margin-top:32px}table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border-bottom:1px solid #ddd;padding:6px;text-align:left;vertical-align:top}th{color:#666;font-weight:500}
.al{color:#a32d2d;font-weight:500}.tag{display:inline-block;background:#eeedfe;color:#3c3489;border-radius:4px;padding:1px 6px;margin:1px;font-size:12px}
.op{border:1px solid #ddd;border-radius:8px;padding:12px;margin:12px 0}.m{color:#666;font-size:12px}
details{margin:4px 0}
</style>
<h1>Suivi du mode opératoire {{ moi }}</h1>
<p class="m">{{ n_posts }} posts, {{ n_acc }} comptes analysés · {{ n_ops }} opération(s) détectée(s) ·
{{ n_alert }} compte(s) en alerte (seuil {{ seuil }}). Ce sont des indices, pas un verdict : l'analyste décide.</p>
{% if eval %}<p class="m">Évaluation sur {{ eval.n_labelled }} comptes étiquetés par une source :
précision {{ eval.precision }}, rappel {{ eval.recall }} (vrais positifs {{ eval.tp }}, faux positifs {{ eval.fp }},
oubliés {{ eval.fn }}).</p>{% endif %}
{% if timeline %}<h2>Frise : activité des comptes en alerte, jour par jour</h2>
<table style="width:auto">{% for d in timeline %}<tr><td class="m">{{ d.jour }}</td>
<td style="width:420px"><div style="background:#c0392b;height:12px;width:{{ d.w_alerte }}px;display:inline-block"></div>
<div style="background:#d5d8dc;height:12px;width:{{ d.w_autres }}px;display:inline-block"></div></td>
<td class="m">{{ d.alerte }} post(s) de comptes en alerte · {{ d.total }} au total</td></tr>{% endfor %}</table>{% endif %}
{% if g %}<p><a href="graphe.html">→ Ouvrir le graphe interactif</a> · {{ g.n_comptes }} comptes, {{ g.n_domaines }} domaines,
{{ g.n_liens }} liens (fichier graphe.gexf pour Gephi)</p>
<h2>Groupes suspects (comptes en alerte reliés entre eux)</h2>
<p class="m">Comptes en alerte qui se répondent, se citent, se taguent, ou poussent le même post précis (hors posts des cibles) : des comptes qui agissent ensemble.
Un lecteur qui dément sous le post d'un bot n'est pas en alerte : il n'entre pas dans le groupe.</p>
{% if groups %}<table><tr><th>Groupe</th><th>Comptes</th><th>Dont étiquetés par une source</th><th>Score moyen</th><th>Membres</th></tr>
{% for r in groups %}<tr><td>{{ r.groupe }}</td><td class="al">{{ r.n_comptes }}</td><td>{{ r.n_etiquetes }}</td>
<td>{{ r.score_moyen }}</td><td class="m">{{ r.comptes }}<br><i>{{ r.pourquoi }}</i></td></tr>{% endfor %}</table>
{% else %}<p class="m">Aucun groupe.</p>{% endif %}{% endif %}

<h2>Opérations (un post semeur cité par plusieurs comptes en réponse aux cibles)</h2>
{% for o in ops %}<div class="op"><b>{{ o.operation }}</b> · score moyen des citeurs <b>{{ o.score_moyen_citeurs }}</b><br>
<span class="m">semeur {{ handles.get(o.seeder, o.seeder) }} · média {{ o.seed_media }} ·
{{ o.n_quoters }} citeurs · {{ o.n_quotes }} citations · {{ o.n_targets }} cible(s) ·
1re citation {{ "%.0f"|format(o.first_quote_delay_min) if o.first_quote_delay_min == o.first_quote_delay_min and o.first_quote_delay_min is not none else "?" }} min après le post semeur ·
intervalle médian {{ "%.0f"|format(o.median_gap_s) if o.median_gap_s == o.median_gap_s and o.median_gap_s is not none else "?" }} s</span>
<p>« {{ o.seed_text[:240] }} »</p>
<span class="m">citeurs : {% for q in o.quoters %}{{ handles.get(q, q) }}{% if not loop.last %}, {% endif %}{% endfor %}</span></div>
{% else %}<p class="m">Aucune opération détectée.</p>{% endfor %}

{% if ioc_hits is not none %}<h2>Correspondances avec des indicateurs publiés ({{ ioc_moi }})</h2>
<p class="m">Liens vers des domaines ou comptes déjà attribués par VIGINUM / le Gnida Project. Indice fort, pas une preuve :
un compte peut partager un lien pour le dénoncer.</p>
{% if ioc_hits %}<table><tr><th>Compte</th><th>Indicateur</th><th>Type</th><th>Date</th></tr>
{% for h in ioc_hits %}<tr><td>{{ h.author_handle }}</td><td>{{ h.indicateur }}</td><td>{{ h.type }}</td><td>{{ h.created_at or "" }}</td></tr>{% endfor %}
</table>{% else %}<p class="m">Aucune correspondance.</p>{% endif %}{% endif %}

{% if ia and ia.complet %}<h2>IA (prototype) : modèle sur le compte et ses voisins du graphe</h2>
<p class="m">Entraîné sur {{ ia.complet.n_entrainement }} comptes (étiquettes fortes VIGINUM / expert + étiquettes faibles tirées des règles).
Test honnête : chaque compte étiqueté par une source est retiré de l'entraînement puis classé parmi tous les comptes.</p>
<table><tr><th>Compte étiqueté</th><th>Rang (modèle complet)</th><th>Rang sans les signes de profil (cas des comptes piratés)</th></tr>
{% for r in ia.complet.comptes_etiquetes_testes %}<tr><td>{{ r.compte }}</td><td>{{ r.rang }} / {{ r.sur }}</td>
<td>{{ ia.sans_signes_de_profil.comptes_etiquetes_testes[loop.index0].rang }} / {{ r.sur }}</td></tr>{% endfor %}</table>
<p class="m">Signes qui pèsent le plus : {% for k, v in ia.signes_les_plus_importants.items() %}{{ k }} ({{ v }}){% if not loop.last %}, {% endif %}{% endfor %}</p>{% endif %}

<h2>Comptes (du plus suspect au moins suspect)</h2>
<table><tr><th>Compte</th><th>Rôle</th><th>Score (règles)</th>{% if ia and ia.complet %}<th>Score IA</th>{% endif %}<th>Pourquoi</th></tr>
{% for a in accounts %}<tr><td><a href="{{ profile_url(a.handle) }}" target="_blank">{{ a.handle }}</a>
{% if a.label == 1 %}<br><span class="tag" style="background:#fdecea;color:#a32d2d" title="{{ a.label_source }}">étiqueté MOI</span>{% endif %}</td><td>{{ a.role }}</td>
<td {% if a.alerte %}class="al"{% endif %}>{{ a.score }}</td>{% if ia and ia.complet %}<td>{{ a.score_ia }}</td>{% endif %}
<td>{% for r, lib, preuve, src in evidence.get(a.did, []) %}<details><summary><span class="tag">{{ lib }}</span></summary>
<span class="m">preuve : {{ preuve }}<br>source : {{ src }}</span></details>{% endfor %}</td></tr>{% endfor %}
</table></html>""")


def timeline(posts, accounts_scored, days: int = 21) -> list[dict]:
    """Posts par jour (les `days` derniers jours de données) : comptes en alerte vs les autres."""
    if posts.empty or accounts_scored.empty:
        return []
    alert = set(accounts_scored.loc[accounts_scored["alerte"], "did"])
    d = posts.assign(jour=posts["created_at"].dt.strftime("%Y-%m-%d"), al=posts["author_did"].isin(alert))
    last = posts["created_at"].max()
    d = d[d["created_at"] >= last - __import__("pandas").Timedelta(days=days)]
    g = d.groupby("jour").agg(total=("uri", "size"), alerte=("al", "sum")).reset_index()
    m = max(int(g["total"].max()), 1)
    return [{"jour": r.jour, "total": int(r.total), "alerte": int(r.alerte),
             "w_alerte": max(int(400 * r.alerte / m), 2 if r.alerte else 0),
             "w_autres": int(400 * (r.total - r.alerte) / m)} for r in g.itertuples()]


def write_report(result, posts, accounts, sig, out: str | Path, eval_=None, ioc_hits=None, gstats=None, ia=None) -> Path:
    handles = dict(zip(accounts["did"], accounts["handle"]))
    html = TPL.render(
        ioc_hits=None if ioc_hits is None else ioc_hits.to_dict("records"),
        ioc_moi=ioc_hits["moi"].iloc[0] if ioc_hits is not None and len(ioc_hits) else "",
        moi=sig.moi, n_posts=len(posts), n_acc=len(result.accounts),
        n_ops=len(result.operations),
        n_alert=int(result.accounts["alerte"].sum()) if len(result.accounts) else 0,
        seuil=sig.params["seuil_alerte"], eval=eval_,
        ops=result.operations.to_dict("records") if len(result.operations) else [],
        accounts=result.accounts.to_dict("records") if len(result.accounts) else [],
        evidence=result.evidence, handles=handles,
        timeline=timeline(posts, result.accounts), ia=ia, g=gstats, groups=gstats["groupes"].head(15).to_dict("records") if gstats and len(gstats["groupes"]) else [],
        profile_url=lambda h: f"https://x.com/{h}" if "." not in str(h) else f"https://bsky.app/profile/{h}",
    )
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
