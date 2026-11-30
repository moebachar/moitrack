"""Applique la signature d'un MOI aux données : règles par compte, opérations, scores expliqués.

Vocabulaire (VIGINUM, Matriochka) :
- cible       : compte de média / fact-checker / personne visée ;
- semeur      : compte qui publie le faux contenu (en 2026 : il tague lui-même les cibles) ;
- citeur      : compte qui cite le post du semeur en réponse à une cible (schéma 2024) ;
- amplificateur : compte qui répond sous un post déjà signalé (ex. « @Grok, peux-tu vérifier ? ») ;
- opération   : un post semeur + l'ensemble des citations qui le poussent vers les cibles.

Score d'un compte : chaque signe trouvé ajoute de la suspicion (poids 1 → 10 %, 2 → 20 %, 3 → 30 %) :
score = 1 − Π(1 − poids/10). Ajouter une règle ne fait jamais baisser le score d'un compte.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

MEDIA = ("video", "images")
QUOTED = re.compile(r"«[^»]*»|“[^”]*”|\"[^\"]*\"")  # passages entre guillemets
LANGS_IGNOREES = {"", "und", "qme", "qht", "zxx", "art", "qam", "qct"}  # codes X sans langue réelle


@dataclass
class Signature:
    moi: str
    params: dict
    rules: dict  # id -> règle (poids, libellé, source, motifs…)
    version: int | str | None = None

    @classmethod
    def load(cls, path: str | Path) -> "Signature":
        s = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls(s["moi"], s["parametres"], {r["id"]: r for r in s["regles"]}, s.get("version"))

    def regex(self, rule_id: str) -> "Motifs | None":
        motifs = self.rules.get(rule_id, {}).get("motifs") or []
        return Motifs(motifs) if motifs else None


def fold(s: str) -> str:
    """Minuscules sans accents (l'OCR des vidéos perd souvent les accents)."""
    s = unicodedata.normalize("NFKD", str(s).lower())
    return "".join(c for c in s if not unicodedata.combining(c)).replace("’", "'")


class Motifs:
    """Expressions régulières de la signature, appliquées au texte sans accents ; les espaces
    deviennent facultatifs, car l'OCR colle souvent les mots (« lareputation deRaphael »)."""

    def __init__(self, motifs: list[str]):
        self.rx = re.compile("|".join(f"(?:{fold(m).replace(' ', r'\s*')})" for m in motifs), re.I)

    def search(self, text) -> bool:
        return bool(self.rx.search(fold(text)))


@dataclass
class Result:
    accounts: pd.DataFrame          # un compte par ligne, score + règles déclenchées
    operations: pd.DataFrame        # une opération par ligne
    evidence: dict = field(default_factory=dict)  # did -> liste de (règle, libellé, preuve, source)


def score_of(fired: list[str], sig: Signature) -> float:
    p = 1.0
    for r in fired:
        p *= 1 - min(sig.rules[r]["poids"], 9) / 10
    return 1 - p


def _lang(s) -> str:
    return str(s or "").split(",")[0].strip().lower()


def reveil_brutal(own: pd.DataFrame, min_days: int) -> str | None:
    """Plus long silence de l'historique ≥ min_days ET langue dominante différente avant / après."""
    s = own.sort_values("created_at")
    if len(s) < 3:
        return None
    gaps = s["created_at"].diff().dt.days
    i = int(gaps.values[1:].argmax()) + 1
    # au moins 2 posts avant le silence : un seul vieux post est souvent un post ÉPINGLÉ, pas un réveil
    if not gaps.iloc[i] >= min_days or i < 2:
        return None
    before = s.iloc[:i]["langs"].map(_lang)
    after = s.iloc[i:]["langs"].map(_lang)
    before, after = before[~before.isin(LANGS_IGNOREES)], after[~after.isin(LANGS_IGNOREES)]
    if before.empty or after.empty:
        return None
    lb, la = before.mode().iloc[0], after.mode().iloc[0]
    if lb == la:
        return None
    return (f"silence de {int(gaps.iloc[i])} j (jusqu'au {s.iloc[i]['created_at']:%d/%m/%Y}), "
            f"langue « {lb} » avant, « {la} » après")


PRESSE = re.compile(r"m[eé]dia|journal|quotidien|hebdo|magazine|news|actualit|information|r[eé]daction|agence|presse|"
                    r"fact.?check|v[eé]rif|d[eé]cod|checknews|t[eé]l[eé]vision|\btv\b|radio|reporter|journalist",
                    re.I)


def press_accounts(accounts: pd.DataFrame, min_followers: int = 10000) -> set:
    """Comptes de médias et de fact-checkers : bio ou nom qui l'indique, et audience établie.
    (Les cibles de Matriochka : « chaque post tague de nombreux médias et fact-checkers », ISD 2026.)"""
    txt = (accounts["handle"].fillna("") + " " + accounts.get("display_name", pd.Series("", index=accounts.index)).fillna("")
           + " " + accounts["description"].fillna("")).astype(str)
    fol = pd.to_numeric(accounts["followers"], errors="coerce").fillna(0)
    return set(accounts.loc[txt.str.contains(PRESSE) & (fol >= min_followers), "did"])


def _first_target(mentions, targets: set) -> str | None:
    for m in mentions if isinstance(mentions, list) else []:
        if m in targets:
            return m
    return None


def max_targets_in_window(times: pd.Series, targets: pd.Series, window: pd.Timedelta) -> int:
    """Plus grand nombre de cibles DIFFÉRENTES visées dans une fenêtre [t, t + window], t = chaque post.
    Même résultat que de filtrer le tableau pour chaque post, mais par recherche dichotomique (temps trié)."""
    t = times.to_numpy(dtype="datetime64[ns]")       # heure UTC, sans fuseau
    ok = ~np.isnat(t)                                # un post sans date n'entre dans aucune fenêtre (comme avant)
    t, tg = t[ok], targets.to_numpy(dtype=object)[ok]
    order = np.argsort(t, kind="stable")
    t, tg = t[order], tg[order]
    lo = np.searchsorted(t, t, side="left")
    hi = np.searchsorted(t, t + np.timedelta64(window), side="right")
    best = 0
    for a, b in zip(lo, hi):
        best = max(best, len({x for x in tg[a:b] if not pd.isna(x)}))
    return best


def detect(posts: pd.DataFrame, accounts: pd.DataFrame, sig: Signature) -> Result:
    P = sig.params
    targets = set(accounts.loc[accounts["is_target"].fillna(False).astype(bool), "did"])
    acc = accounts.set_index("did")
    verif, recit = sig.regex("demande_verification"), sig.regex("recit_connu")
    logo = sig.regex("video_aux_couleurs_d_un_media")
    posts = posts.copy()
    for col in ("views", "video_text", "video_cluster", "logo_media", "groupe_texte"):
        if col not in posts:
            posts[col] = None
    # vidéos identiques publiées par plusieurs comptes (empreintes calculées par video.py)
    cluster_authors = posts.dropna(subset=["video_cluster"]).groupby("video_cluster")["author_did"].nunique()
    text_authors = posts.dropna(subset=["groupe_texte"]).groupby("groupe_texte")["author_did"].nunique()
    press = press_accounts(accounts) if "tague_des_medias" in sig.rules else set()

    # Cible visée par chaque post : racine ou parent du fil, sinon première cible mentionnée
    posts["mention_target"] = posts["mentions"].map(lambda m: _first_target(m, targets))
    posts["target"] = (posts["reply_root_author"].where(posts["reply_root_author"].isin(targets))
                       .fillna(posts["reply_parent_author"].where(posts["reply_parent_author"].isin(targets)))
                       .fillna(posts["mention_target"]).fillna(posts["target_did"]))

    # Messages adressés à une cible : réponse dans le fil d'une cible, citation d'un post de la cible,
    # mention d'une cible (collecte X), ou post qui tague une cible
    to_target = posts[
        posts["reply_root_author"].isin(targets) | posts["reply_parent_author"].isin(targets)
        | posts["role"].isin(["quote", "mention"]) | posts["mention_target"].notna()
    ]
    to_target = to_target[~to_target["author_did"].isin(targets)]

    # --- Opérations (schéma 2024) : une citation d'un post d'un autre compte, en réponse à une cible ---
    quoting = to_target[to_target["quote_uri"].notna()
                        & (to_target["quote_author"] != to_target["author_did"])]
    by_uri = posts.set_index("uri")
    ops = []
    for seed_uri, grp in quoting.groupby("quote_uri"):
        quoters = grp["author_did"].unique()
        if len(quoters) < P["operation_min_citeurs"]:
            continue
        seed = by_uri.loc[seed_uri] if seed_uri in by_uri.index else None
        seed_time = seed["created_at"] if seed is not None else pd.NaT
        times = grp["created_at"].sort_values()
        delay = (times.iloc[0] - seed_time).total_seconds() / 60 if pd.notna(seed_time) else None
        gaps = times.diff().dt.total_seconds().dropna()
        ops.append({
            "operation": f"op_{len(ops) + 1:03d}",
            "seed_uri": seed_uri,
            "seeder": grp["quote_author"].iloc[0],
            "seed_text": seed["text"] if seed is not None else "",
            "seed_media": seed["embed_type"] if seed is not None else "inconnu",
            "seed_time": seed_time,
            "n_quoters": len(quoters),
            "n_quotes": len(grp),
            "n_targets": grp["target"].nunique(),
            "first_quote_delay_min": delay,
            "median_gap_s": gaps.median() if len(gaps) else None,
            "quoters": list(quoters),
        })
    ops_df = pd.DataFrame(ops)
    seeders = set(ops_df["seeder"]) if len(ops_df) else set()
    quoters_all = set(quoting["author_did"])

    # --- Posts déjà signalés par une source EXTÉRIEURE : post désigné par un expert, post d'un compte
    #     étiqueté (VIGINUM…). Pas les semeurs d'opérations trouvées par l'outil lui-même : sinon citer
    #     un post compterait deux fois (cite_un_semeur + amplifie_un_signale), raisonnement circulaire. ---
    labelled = set()
    if "label" in accounts:
        labelled = set(accounts.loc[accounts["label"].fillna(0).astype(float) == 1, "did"])
    flagged = set(posts.loc[posts["role"].eq("signale_par_expert") | posts["author_did"].isin(labelled), "uri"])

    # Signature v2 : une alerte exige au moins un signe PROPRE AU MOI (liste « signes_forts » de la
    # signature) OU d'être citeur dans une opération détectée (≥ 2 comptes citant le même post sous des
    # cibles : structure VIGINUM 2024 §2.1). Sans cette liste (v1), le score seul décide.
    strong = set(P.get("signes_forts") or [])
    op_quoters = {q for qs in ops_df["quoters"] for q in qs} if len(ops_df) else set()

    # --- Règles par compte ---
    rows, evidence = [], {}
    actors = set(posts["author_did"].dropna()) - targets
    # posts qui contiennent un média, calculés UNE fois (avant : tous les posts étaient reparcourus pour chaque
    # compte qui cite, ce qui rendait la détection proportionnelle au carré de la taille des données)
    media_uris = set(posts.loc[posts["embed_type"].str.contains("|".join(MEDIA), na=False), "uri"])
    # posts rangés par auteur UNE fois (sinon on reparcourt tous les posts pour chaque compte)
    posts = posts.sort_values("created_at")
    # Pour la boucle : seulement les colonnes utiles, texte en objets Python. Chaque filtre par compte recopie
    # toutes les colonnes ; avec ~30 colonnes au format Arrow, ce coût fixe dominait (profil du 30 nov.).
    # Résultats vérifiés IDENTIQUES (comptes, scores, preuves, opérations) avant / après.
    loop_cols = [c for c in ("author_did", "author_handle", "created_at", "uri", "embed_type", "reply_parent_uri",
                             "mentions", "views", "role", "quote_uri", "quote_author", "text", "video_text",
                             "logo_media", "groupe_texte", "video_cluster", "target", "langs") if c in posts]

    def _light(df: pd.DataFrame) -> pd.DataFrame:
        d = df[loop_cols].copy()
        for c in d.columns:
            if pd.api.types.is_string_dtype(d[c]) and not pd.api.types.is_object_dtype(d[c]):
                d[c] = d[c].astype(object)
        return d
    posts = _light(posts)
    by_author = dict(tuple(posts.groupby("author_did", sort=False)))
    tt_by_author = dict(tuple(_light(to_target).sort_values("created_at").groupby("author_did", sort=False)))
    empty_tt = _light(to_target.iloc[0:0])
    for did in actors:
        fired = []
        own = by_author[did]
        recent = own[own["created_at"] >= own["created_at"].max() - pd.Timedelta(days=P["fenetre_recente_jours"])]
        mine = tt_by_author.get(did, empty_tt)
        a = acc.loc[did] if did in acc.index else None

        if a is not None:
            if pd.notna(a["created_at"]) and len(own):
                age = (own["created_at"].min() - a["created_at"]).days
                if age <= P["age_compte_max_jours"]:
                    fired.append(("compte_recent", f"créé {age} j avant sa 1re activité observée"))
            if not str(a["description"] or "").strip():
                fired.append(("sans_bio", "biographie vide"))
            if pd.notna(a["followers"]) and a["followers"] <= P["abonnes_max"]:
                fired.append(("sans_abonnes", f"{int(a['followers'])} abonnés"))
            if pd.notna(a["follows"]) and a["follows"] <= P["abonnements_max"]:
                fired.append(("sans_abonnements", f"{int(a['follows'])} abonnements"))

        r = reveil_brutal(own, P["reveil_inactivite_jours"])
        if r:
            fired.append(("reveil_brutal", r))

        q = mine[mine["quote_uri"].notna() & (mine["quote_author"] != did)]
        if len(q):
            fired.append(("cite_un_semeur", f"{len(q)} réponse(s) citant le post d'un autre compte"))
        if len(mine):
            n_max = max_targets_in_window(mine["created_at"], mine["target"],
                                          pd.Timedelta(hours=P["fenetre_multi_cibles_heures"]))
            if n_max >= P["multi_cibles_min"]:
                fired.append(("multi_cibles", f"{n_max} cibles différentes en {P['fenetre_multi_cibles_heures']} h"))
            gaps = mine["created_at"].diff().dt.total_seconds().dropna()
            if len(gaps) >= 2 and gaps.median() <= P["rafale_intervalle_median_s"]:
                fired.append(("rafale", f"intervalle médian {gaps.median():.0f} s entre réponses"))
        if did in seeders:
            n_ops = int((ops_df["seeder"] == did).sum())
            n_q = int(ops_df.loc[ops_df["seeder"] == did, "n_quoters"].sum())
            fired.append(("semeur_d_operation", f"{n_ops} opération(s), cité par {n_q} compte(s)"))
        if did in seeders and did in quoters_all:
            fired.append(("change_de_role", "semeur ET citeur dans des opérations différentes"))

        # post semeur 2026 : média, pas une réponse, tague beaucoup de comptes
        own_media = recent[recent["embed_type"].str.contains("|".join(MEDIA), na=False)]
        massive = own_media[own_media["reply_parent_uri"].isna()
                            & (own_media["mentions"].map(len) >= P["tags_min"])]
        if len(massive):
            fired.append(("tague_en_masse", f"{len(massive['mentions'].iloc[0])} comptes tagués dans "
                                            f"{massive['uri'].iloc[0]}"))
        if press:
            n_press = own_media["mentions"].map(lambda m: len(set(m) & press) if isinstance(m, list) else 0)
            pm = own_media[(n_press >= P.get("tags_medias_min", 3)) & own_media["reply_parent_uri"].isna()]
            if len(pm):
                fired.append(("tague_des_medias", f"{int(n_press[pm.index].max())} médias ou fact-checkers tagués "
                                                  f"dans {pm['uri'].iloc[0]}"))
        seeded_media = (did in seeders and own[own["uri"].isin(ops_df["seed_uri"])]["embed_type"]
                        .str.contains("|".join(MEDIA)).any()) or len(massive)
        if len(q) and q["quote_uri"].isin(media_uris).any():
            fired.append(("semeur_media", "le post cité contient une vidéo ou une image"))
        elif seeded_media:
            fired.append(("semeur_media", "son post semé contient une vidéo ou une image"))

        if a is not None and pd.notna(a["followers"]):
            # seulement les posts ORIGINAUX avec média (la source parle de la portée des vidéos) :
            # une simple réponse sous un post viral fait souvent beaucoup de vues sans rien d'anormal
            v = own_media[own_media["reply_parent_uri"].isna()]
            v = v[pd.to_numeric(v["views"], errors="coerce").fillna(0)
                  >= max(P["vues_min"], P["vues_ratio_min"] * max(a["followers"], 1))]
            if len(v):
                fired.append(("vues_anormales", f"{int(v['views'].iloc[0]):,} vues pour {int(a['followers'])} "
                                                f"abonnés ({v['uri'].iloc[0]})".replace(",", " ")))

        amp = recent[(recent["role"] != "reponse_expert")
                     & (recent["reply_parent_uri"].isin(flagged) | recent["quote_uri"].isin(flagged))]
        amp = amp[~amp["uri"].isin(flagged)]
        if len(amp):
            ref = amp["reply_parent_uri"].where(amp["reply_parent_uri"].isin(flagged), amp["quote_uri"]).iloc[0]
            fired.append(("amplifie_un_signale", f"répond à / cite {ref}"))

        texts = pd.concat([mine["text"], recent["text"]]).dropna()
        if verif is not None:
            hits = texts[texts.map(verif.search)]
            if len(hits):
                fired.append(("demande_verification", f"« {hits.iloc[0][:80]} »"))
        if recit is not None:
            # un récit cité ENTRE GUILLEMETS dans le texte sert en général à le dénoncer (experts,
            # journalistes) : on l'ignore. Le texte lu dans les vidéos, lui, compte en entier.
            own_words = texts.map(lambda t: QUOTED.sub(" ", t))
            pool = pd.concat([own_words, recent["video_text"].dropna()]) if "video_text" in recent else own_words
            hits = pool[pool.map(recit.search)]
            if len(hits):
                fired.append(("recit_connu", f"« {hits.iloc[0][:100]} »"))
        if len(q) and (q["text"].str.len() <= P["texte_court_max_caracteres"]).mean() >= 0.5:
            fired.append(("texte_court", "texte ajouté de moins de "
                          f"{P['texte_court_max_caracteres']} caractères"))
        if pd.concat([mine["mentions"], recent["mentions"]]).map(
                lambda m: bool(set(m) & targets) if isinstance(m, list) else False).any():
            fired.append(("tague_des_cibles", "mentionne au moins une cible"))

        vt = recent.dropna(subset=["video_text"])
        if logo is not None and len(vt) and a is not None and (pd.isna(a["followers"]) or a["followers"] < P["gros_compte_abonnes"]):
            hit = vt[vt["video_text"].map(logo.search)]
            if len(hit):
                name = logo.rx.search(fold(hit["video_text"].iloc[0])).group(0)
                fired.append(("video_aux_couleurs_d_un_media", f"« {name} » lu dans la vidéo {hit['uri'].iloc[0]}"))
        small = a is not None and (pd.isna(a["followers"]) or a["followers"] < P["gros_compte_abonnes"])
        lg = recent.dropna(subset=["logo_media"])
        if small and len(lg) and not any(r == "video_aux_couleurs_d_un_media" for r, _ in fired):
            fired.append(("video_aux_couleurs_d_un_media", f"logo « {lg['logo_media'].iloc[0]} » reconnu dans "
                                                           f"{lg['uri'].iloc[0]}"))
        st = recent.dropna(subset=["groupe_texte"])
        st = st[st["groupe_texte"].map(text_authors) >= 2]
        if len(st):
            g = st["groupe_texte"].iloc[0]
            others = posts[(posts["groupe_texte"] == g) & (posts["author_did"] != did)]["author_handle"].unique()
            fired.append(("meme_texte", f"même texte que {', '.join('@' + str(h) for h in others[:3])}"))
        shared = recent.dropna(subset=["video_cluster"])
        shared = shared[shared["video_cluster"].map(cluster_authors) >= 2]
        if len(shared):
            c = shared["video_cluster"].iloc[0]
            others = posts[(posts["video_cluster"] == c) & (posts["author_did"] != did)]["author_handle"].unique()
            fired.append(("meme_video", f"même vidéo que {', '.join('@' + str(h) for h in others[:3])}"))

        fired = [(r, e) for r, e in fired if r in sig.rules]
        role = ("semeur+citeur" if did in seeders and did in quoters_all
                else "semeur" if did in seeders or len(massive) else "citeur" if did in quoters_all
                else "amplificateur" if len(amp) else "répondant" if len(mine) else "autre")
        score = score_of([r for r, _ in fired], sig)
        rows.append({
            "did": did,
            "handle": a["handle"] if a is not None else did,
            "role": role,
            "n_replies_to_targets": len(mine),
            "n_posts": len(own),
            "score": round(score, 3),
            "alerte": score >= P["seuil_alerte"] and (not strong or bool(strong & {r for r, _ in fired})
                                                       or did in op_quoters),
            "regles": ", ".join(r for r, _ in fired),
            "label": a.get("label") if a is not None else None,
            "label_source": a.get("label_source") if a is not None else None,
        })
        evidence[did] = [(r, sig.rules[r]["libelle"], e, sig.rules[r]["source"]) for r, e in fired]

    acc_df = pd.DataFrame(rows).sort_values("score", ascending=False) if rows else pd.DataFrame()
    if len(ops_df):
        sc = acc_df.set_index("did")["score"]
        ops_df["score_moyen_citeurs"] = ops_df["quoters"].map(lambda qs: round(sc.reindex(qs).mean(), 3))
        ops_df = ops_df.sort_values("score_moyen_citeurs", ascending=False)
    return Result(acc_df, ops_df, evidence)


def evaluate(result: Result, labels: pd.DataFrame) -> dict:
    """Compare les alertes à des étiquettes d'analyste (colonnes : handle, label 1/0)."""
    m = result.accounts.drop(columns=["label"], errors="ignore").merge(
        labels[["handle", "label"]], on="handle", how="inner")
    if m.empty:
        return {"n_labelled": 0}
    tp = int(((m["alerte"]) & (m["label"] == 1)).sum())
    fp = int(((m["alerte"]) & (m["label"] == 0)).sum())
    fn = int((~m["alerte"] & (m["label"] == 1)).sum())
    return {
        "n_labelled": len(m),
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "tp": tp, "fp": fp, "fn": fn,
    }
