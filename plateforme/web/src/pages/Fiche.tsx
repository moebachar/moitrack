// Fiche compte (le cœur, façon page profil LinkedIn) : en-tête, « Pourquoi ce compte est signalé » (raison,
// preuve, source), preuve visuelle, sections repliées, et le panneau « Donner mon avis ».
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, lienCompte, urlMedia } from "../lib/api";
import { BandeauFiche } from "../components/Pictos";
import { useCtx } from "../lib/contexte";
import { arobase, date, dateHeure, nombre } from "../lib/format";
import type { Fiche as TFiche, Publication, Raison, Suivi } from "../lib/types";
import { BadgePlateforme, BadgeStatut, Bouton, Carte, FilAriane, Tag, Chargement, Erreur, Etiquette, LienTexte, MentionIA, Page,
  Panneau, Repliable, cn } from "../components/ui";

const OPTIONS = [
  { id: "bot", lib: "Bot de la campagne", aide: "Compte automatisé ou piloté au service de l'opération." },
  { id: "humain", lib: "Humain", aide: "Une vraie personne, même si elle relaie la vidéo." },
  { id: "autre", lib: "Autre faux compte", aide: "Compte inauthentique, mais sans lien avec cette campagne." },
  { id: "nsp", lib: "Je ne sais pas", aide: "Les indices ne suffisent pas pour trancher." },
];
// Libellés pour un analyste non technicien (recette du 2 déc.) ; le nom technique reste dans l'info-bulle
const LIB_SCORE: Record<string, [string, string]> = {
  regles: ["Raisons tirées des rapports d'experts", "règles sourcées de la signature"],
  ia: ["Apprentissage sur les signes du compte", "modèle « IA complète »"],
  ia_sans_profil: ["Apprentissage sans les signes de profil", "modèle « IA sans signes de profil »"],
  gnn: ["Apprentissage sur le réseau des comptes", "GNN (réseau de neurones sur le graphe)"],
  gnn_sans_profil: ["Réseau des comptes, sans les signes de profil", "GNN sans signes de profil"],
  pagerank: ["Proximité avec des bots déjà confirmés", "PageRank personnalisé"],
};
const LIB_RETENU: Record<string, string> = {
  "alerte des règles": "il déclenche une alerte", "groupe suspect": "il fait partie d'un groupe suspect",
  "étiqueté": "il a déjà été vérifié", "top 100 regles": "il est parmi les 100 plus suspects selon les raisons",
  "top 100 ia": "il est parmi les 100 plus suspects selon l'apprentissage",
  "top 100 ia_sans_profil": "il est parmi les 100 plus suspects selon l'apprentissage sans profil",
  "top 100 gnn": "il est parmi les 100 plus suspects selon le réseau des comptes",
  "top 100 gnn_sans_profil": "il est parmi les 100 plus suspects selon le réseau des comptes (sans profil)",
  "top 100 pagerank": "il est parmi les 100 plus proches de bots confirmés",
};
// Source lisible : sans chemins de code ni noms d'algorithmes (le texte complet reste dans l'info-bulle)
const sourceLisible = (t: string) =>
  t.replace(/\s*\((?:[^()]*\/)?[\w.]+\.py\)/g, "").replace(/\s*[;,]?\s*[^;,]*\b[\w./-]+\.py\b/g, "").replace(/empreintes?\s+PDQ\s*\+\s*DINOv2/gi, "comparaison des images")
    .replace(/\s*\([^()]*\b(PDQ|DINOv2|GNN|PageRank)\b[^()]*\)/gi, "")
    .replace(/empreintes?\s+PDQ(\s*\(Meta\))?/gi, "comparaison des images")
    .replace(/\s+,/g, ",").replace(/\s{2,}/g, " ").trim();
const MAX_RAISONS = 5;

function Media({ id, type, className }: { id: string; type?: string; className?: string }) {
  return type === "video"
    ? <video src={urlMedia(id)} poster={urlMedia(id, true)} controls preload="none" className={cn("h-full w-full bg-[#161616] object-contain", className)} />
    : <img src={urlMedia(id)} alt="Média publié par le compte" loading="lazy" className={cn("h-full w-full bg-grille object-contain", className)} />;
}

// Les liens bruts de la preuve sont montrés dans « Voir la preuve » : ici, une phrase lisible.
const texteDePreuve = (p: string) =>
  p.replace(/\s*\(\s*https?:\/\/[^)\s]+\s*\)/g, "").replace(/https?:\/\/\S+/g, "une publication").replace(/\s+/g, " ").trim();

// Lien qui quitte la plateforme : signalé (recette du 2 déc. : « lien externe sans le signaler »)
export function LienExterne({ href, children, className }: { href: string; children: React.ReactNode; className?: string }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className={className} title="S'ouvre sur la plateforme d'origine, dans un nouvel onglet">
      {children}<span aria-hidden> ↗</span><span className="sr-only"> (nouvel onglet, site externe)</span>
    </a>
  );
}

// Thème de la raison (design v3) : usurpation de média, coordination, contenu, comportement, profil du compte
const THEME_RAISON = (r: Raison): [string, string, string] => {
  if (r.regle === "video_aux_couleurs_d_un_media") return ["Usurpation de média", "#FAF0F9", "#7E3A76"];
  if (["meme_video", "meme_texte", "rafale", "amplifie_un_signale", "semeur_d_operation"].includes(r.regle)) return ["Coordination", "#EDF0FC", "#34497F"];
  if (r.famille === "contenu") return ["Contenu", "#E3F6F2", "#006B60"];
  if (r.famille === "compte") return ["Profil du compte", "#FDF6E3", "#6E5714"];
  return ["Comportement", "#FDEFE9", "#9A3F1E"];
};

function CarteRaison({ r, n }: { r: Raison; n: number }) {
  const [ouverte, setOuverte] = useState(false);
  const [theme, fond, encre] = THEME_RAISON(r);
  return (
    <div className="flex gap-3.5 border border-bord px-4 py-4 sm:px-5">
      <span className="flex h-[30px] w-[30px] shrink-0 items-center justify-center bg-accent-clair text-sm font-bold text-accent">{n}</span>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <Tag fond={fond} texte={encre}>{theme}</Tag>
        <div className="text-[17px] leading-6 font-medium">{r.libelle}</div>
        <div className="text-sm leading-[22px] text-second">
          Preuve : {texteDePreuve(r.preuve)} ·{" "}
          <LienTexte onClick={() => setOuverte(!ouverte)} aria-expanded={ouverte}>{ouverte ? "Masquer la preuve" : "Voir la preuve"}</LienTexte>
        </div>
        {r.comptes_cites && r.comptes_cites.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-[13px] text-second">
            Comptes cités :
            {r.comptes_cites.map((c) => c.retenu && c.id
              ? <Link key={c.pseudo} to={lienCompte(c.id)} className="rounded-full border border-bord px-2 py-0.5 font-medium no-underline hover:bg-survol">@{c.pseudo}</Link>
              : <span key={c.pseudo} className="rounded-full border border-dashed border-bord px-2 py-0.5" title="Compte sans fiche dans cette analyse">@{c.pseudo}</span>)}
          </div>
        )}
        <div className="text-[13px] leading-5 text-discret" title={r.source}>Source : {sourceLisible(r.source)}</div>
        {ouverte && (
          <div className="mt-1.5 flex flex-col bg-page px-4 py-1">
            {r.extraits.length === 0 && (
              <div className="py-3 text-sm text-second">Cette preuve est calculée sur l'ensemble des publications du compte (voir la section Publications).</div>
            )}
            {r.extraits.map((e) => (
              <div key={e.lien} className="flex flex-col gap-1 border-b border-bord py-3 last:border-b-0">
                <div className="text-[13px] text-discret">{e.contexte} · {dateHeure(e.date)} · <LienExterne href={e.lien}>voir la publication d'origine</LienExterne></div>
                {e.texte && <div className="text-sm leading-[22px] whitespace-pre-line">« {e.texte} »</div>}
                {e.texte_lu && <div className="text-[13px] leading-5 text-second">Texte lu dans le média : « {e.texte_lu} »</div>}
                {e.medias.length > 0 && (
                  <div className="mt-1 flex gap-2">
                    {e.medias.slice(0, 3).map((m) => <img key={m} src={urlMedia(m, true)} alt="" loading="lazy" className="h-20 w-20 border border-bord object-cover" onError={(ev) => (ev.currentTarget.style.display = "none")} />)}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function PreuveVisuelle({ f }: { f: TFiche }) {
  const v = f.visuelle;
  if (!v) return null;
  if (v.type === "correspondance") {
    return (
      <Carte className="flex flex-col gap-4 px-4 pt-6 pb-7 sm:px-8" aria-labelledby="titre-visuel">
        <div>
          <h2 id="titre-visuel" className="m-0 text-[22px] leading-7 font-bold">Preuve visuelle</h2>
          <p className="m-0 mt-1 text-sm leading-[22px] text-second">À gauche, l'image montrée par les experts. À droite, l'image retrouvée chez ce compte.</p>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <figure className="m-0 flex flex-col gap-2.5">
            <div className="h-[220px] overflow-hidden border border-bord"><img src={`/api/references/${v.reference}`} alt="Capture d'expert" className="h-full w-full bg-grille object-contain" /></div>
            <figcaption className="text-sm"><strong className="font-semibold">Image montrée par l'expert</strong><br /><span className="text-[13px] text-discret">{v.reference}</span></figcaption>
          </figure>
          <figure className="m-0 flex flex-col gap-2.5">
            <div className="h-[220px] overflow-hidden border border-bord"><Media id={v.media} type="video" /></div>
            <figcaption className="text-sm"><strong className="font-semibold">Image retrouvée chez ce compte</strong></figcaption>
          </figure>
        </div>
        <div className="bg-page px-4 py-3 text-sm">Ressemblance des images : {v.cos?.toFixed(2).replace(".", ",")} (seuil 0,72, fixé avant le lot 3). À vérifier à l'œil.</div>
      </Carte>
    );
  }
  return (
    <Carte className="flex flex-col gap-4 px-4 pt-6 pb-7 sm:px-8" aria-labelledby="titre-visuel">
      <div>
        <h2 id="titre-visuel" className="m-0 text-[22px] leading-7 font-bold">Preuve visuelle</h2>
        <p className="m-0 mt-1 text-sm leading-[22px] text-second">Le média aux couleurs d'un média connu, et ce que l'outil y a lu.</p>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <figure className="m-0 flex flex-col gap-2.5">
          <div className="h-[260px] overflow-hidden border border-bord"><Media id={v.media} type={v.media_type} /></div>
          <figcaption className="text-sm"><strong className="font-semibold">Publié par {arobase(f.pseudo, f.plateforme)}</strong><br />
            <span className="text-[13px] text-discret">le {dateHeure(v.date)} · {v.post && <LienExterne href={v.post}>voir la publication d'origine</LienExterne>}</span></figcaption>
        </figure>
        <div className="flex flex-col gap-3 text-sm leading-[22px]">
          <div className="flex flex-col gap-1"><span className="text-[13px] font-medium text-second">Nom de média lu</span><span className="text-[15px] font-medium">« {v.nom_lu} »</span></div>
          {v.texte_lu && <div className="flex flex-col gap-1"><span className="text-[13px] font-medium text-second">Texte lu à l'écran</span><span className="line-clamp-6">{v.texte_lu}</span></div>}
          {v.lecture_ia?.resume && (
            <div className="flex flex-col gap-2 bg-page px-4 py-3">
              <MentionIA />
              <span>{v.lecture_ia.resume}</span>
            </div>
          )}
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 bg-page px-4 py-3 text-sm">
        <span>Comparez avec les captures publiées par les experts dans la page Preuves.</span>
        <Link to={`/preuves?media=${encodeURIComponent(v.media)}`} className="font-medium">Voir dans Preuves</Link>
      </div>
    </Carte>
  );
}

function LignePublication({ p }: { p: Publication }) {
  return (
    <div className="flex gap-4 border-t border-bord py-3">
      <span className="w-[120px] shrink-0 text-[13px] text-discret">{date(p.date, false)}{p.date ? `, ${p.date.slice(11, 16)}` : ""}</span>
      <span className="min-w-0 text-sm leading-[22px]">
        {(p.repond_a || p.cite) && <span className="text-second">{p.repond_a ? `Répond à @${p.repond_a}` : ""}{p.cite ? ` en citant @${p.cite}` : ""} : </span>}
        {p.texte ? `« ${p.texte.slice(0, 280)}${p.texte.length > 280 ? "…" : ""} »` : <span className="text-discret">(sans texte)</span>}
        {p.medias.length > 0 && <span className="text-discret"> · {p.medias.length} média{p.medias.length > 1 ? "s" : ""}</span>}
        {p.url && <> · <LienExterne href={p.url} className="text-[13px]">voir l'original</LienExterne></>}
      </span>
    </div>
  );
}

function SectionsRepliees({ f }: { f: TFiche }) {
  const [toutes, setToutes] = useState<Publication[] | null>(null);
  const charger = async () => setToutes((await api.get<{ publications: Publication[] }>(`/api/publications/${f.id}?limite=200`)).publications);
  const autres = f.raisons.slice(MAX_RAISONS);
  return (
    <Carte className="overflow-hidden" aria-label="Informations complémentaires">
      <Repliable premier titre="Publications" resume={`${nombre(f.n_publications)} collectées${f.n_publications_plateforme ? ` · ${nombre(f.n_publications_plateforme)} sur la plateforme` : ""}`}>
        {(toutes ?? f.publications).map((p) => <LignePublication key={p.id} p={p} />)}
        {!toutes && f.n_publications > f.publications.length && (
          <div className="border-t border-bord pt-3"><LienTexte onClick={charger} className="text-sm no-underline">Voir les {nombre(f.n_publications)} publications</LienTexte></div>
        )}
      </Repliable>
      <Repliable titre="Médias" resume={f.n_medias > 1 ? `${f.n_medias} images et vidéos` : `${f.n_medias} image ou vidéo`}>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {f.medias.map((m) => (
            <Link key={m.id} to={`/preuves?media=${encodeURIComponent(m.id)}`} className="relative block h-24 overflow-hidden border border-bord bg-grille">
              {m.disponible && <img src={urlMedia(m.id, true)} alt="" loading="lazy" className="h-full w-full object-cover" onError={(e) => (e.currentTarget.style.display = "none")} />}
              <span className="absolute bottom-1.5 left-1.5 rounded bg-white/90 px-1.5 text-xs text-second">{m.type === "video" ? "Vidéo" : "Image"}{(m.n_comptes ?? 1) > 1 ? ` · ${m.n_comptes} comptes` : ""}</span>
            </Link>
          ))}
        </div>
        {f.n_medias === 0 && <p className="m-0 text-sm text-second">Aucun média collecté pour ce compte.</p>}
      </Repliable>
      <Repliable titre="Comptes liés" resume={`${f.n_comptes_lies} compte${f.n_comptes_lies > 1 ? "s" : ""}`}>
        <div className="flex flex-wrap gap-2">
          {f.comptes_lies.map((c) => (
            <Link key={c.id} to={lienCompte(c.id)} title={c.lien.join(", ")}
              className={cn("inline-flex h-8 items-center gap-2 rounded-full border px-3 text-sm !text-texte no-underline hover:bg-survol", c.alerte ? "border-accent" : "border-bord")}>
              {arobase(c.pseudo, c.plateforme)} <span className="text-[13px] text-discret">{c.lien[0] ?? ""}</span>
            </Link>
          ))}
        </div>
        {f.n_comptes_lies === 0 ? <p className="m-0 text-sm text-second">Aucun lien direct avec un autre compte retenu.</p>
          : <Link to={`/reseau?compte=${encodeURIComponent(f.id)}`} className="mt-3 inline-block text-sm font-medium">Voir dans le réseau</Link>}
      </Repliable>
      {f.lectures_ia.length > 0 && (
        <Repliable titre="Ce que dit le contenu" resume={`lecture de ${f.lectures_ia.length} publication${f.lectures_ia.length > 1 ? "s" : ""} par l'IA`}>
          <div className="flex flex-col gap-3">
            <div><MentionIA /></div>
            {f.lectures_ia.map((l) => (
              <div key={l.post_id} className="flex flex-col gap-1 border-t border-bord pt-3 text-sm leading-[22px]">
                <span>{l.resume}</span>
                <span className="text-[13px] text-discret">
                  {l.personne_visee ? `Personne visée : ${l.personne_visee}` : "Aucune personne accusée"}
                  {l.media_presente_comme_source ? ` · Média présenté comme source : ${l.media_presente_comme_source}` : ""}
                  {l.denonce_ou_refute ? " · le post dénonce ce contenu" : ""} · <LienExterne href={l.post_id}>publication d'origine</LienExterne>
                </span>
              </div>
            ))}
          </div>
        </Repliable>
      )}
      <Repliable titre="Détails techniques" resume="scores des méthodes">
        <table className="w-full border-collapse text-sm tabular">
          <thead><tr className="text-left text-[13px] text-second">
            <th className="border-b border-bord py-2.5 font-medium">Méthode</th>
            <th className="border-b border-bord py-2.5 text-right font-medium">Score</th>
            <th className="border-b border-bord py-2.5 text-right font-medium">Classement (1 = plus suspect)</th></tr></thead>
          <tbody>
            {Object.entries(f.scores || {}).map(([k, v]) => (
              <tr key={k}><td className="border-b border-grille py-2.5" title={LIB_SCORE[k]?.[1]}>{LIB_SCORE[k]?.[0] ?? k}</td>
                <td className="border-b border-grille py-2.5 text-right">{v.toFixed(2).replace(".", ",")}</td>
                <td className="border-b border-grille py-2.5 text-right text-discret">{f.rangs?.[k] ? nombre(f.rangs[k]) : "—"}</td></tr>
            ))}
          </tbody>
        </table>
        {autres.length > 0 && (
          <p className="m-0 mt-3 text-sm text-second">Autres signes plus faibles : {autres.map((r) => r.libelle.toLowerCase()).join(" ; ")}.</p>
        )}
        <p className="m-0 mt-3 text-[13px] leading-5 text-second">
          Un score sert à repérer, pas à prouver. Ce compte est dans l'analyse parce que{" "}
          {(f.pourquoi_retenu ?? []).map((x) => LIB_RETENU[x] ?? x).join(" ; ")}.
        </p>
      </Repliable>
    </Carte>
  );
}

function PanneauAvis({ f, ouvert, onFermer }: { f: TFiche; ouvert: boolean; onFermer: () => void }) {
  const qc = useQueryClient();
  const nav = useNavigate();
  const [choix, setChoix] = useState<string | null>(f.mon_avis?.verdict ?? null);
  const [commentaire, setCommentaire] = useState("");
  const m = useMutation({
    mutationFn: () => api.post<Suivi>(`/api/avis/${f.id}`, { verdict: choix, commentaire }),
    onSuccess: () => qc.invalidateQueries(),
  });
  const fermer = () => { m.reset(); onFermer(); };
  const libChoix = OPTIONS.find((o) => o.id === choix)?.lib;
  const suivante = async () => {
    const r = await api.get<{ id: string | null }>(`/api/alertes/prochaine?apres=${encodeURIComponent(f.id)}`);
    fermer();
    nav(r.id ? lienCompte(r.id) : "/alertes");
  };
  return (
    <Panneau ouvert={ouvert} onFermer={fermer} titre="Donner mon avis" sous={`sur ${arobase(f.pseudo, f.plateforme)}`}
      pied={m.isSuccess ? <>
        <Bouton onClick={fermer}>Rester sur la fiche</Bouton>
        <Bouton variante="primaire" onClick={suivante}>Alerte suivante</Bouton>
      </> : <>
        <Bouton onClick={fermer}>Annuler</Bouton>
        <Bouton variante="primaire" disabled={!choix || m.isPending} onClick={() => m.mutate()}>{m.isPending ? "Enregistrement…" : "Enregistrer mon avis"}</Bouton>
      </>}>
      {m.isSuccess ? (
        <div className="flex flex-col items-start gap-4 py-5">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-[#B8FEC9]">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#136A33" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M20 6 9 17l-5-5" /></svg>
          </span>
          <div className="text-xl leading-7 font-semibold">Avis enregistré</div>
          <div className="text-[15px] leading-6 text-second">Votre avis : <strong className="font-semibold text-texte">{libChoix}</strong><br />
            L'alerte passe au statut <strong className="font-semibold text-texte">{m.data.statut_libelle}</strong>.</div>
          {commentaire.trim() && <div className="w-full bg-page px-4 py-3 text-sm leading-[22px] text-second">« {commentaire.trim()} »</div>}
        </div>
      ) : (
        <>
          <fieldset className="m-0 flex flex-col gap-2.5 border-0 p-0">
            <legend className="mb-2.5 p-0 text-[15px] font-semibold">Selon vous, ce compte est :</legend>
            {OPTIONS.map((o) => (
              <label key={o.id} className={cn("flex cursor-pointer items-start gap-3 border-[1.5px] px-4 py-3.5 hover:border-accent",
                choix === o.id ? "border-accent bg-accent-clair" : "border-bord bg-surface")}>
                <input type="radio" name="avis" value={o.id} checked={choix === o.id} onChange={() => setChoix(o.id)} className="mt-[3px] h-4 w-4 accent-accent" />
                <span className="flex flex-col gap-0.5"><span className="text-[15px] font-semibold">{o.lib}</span><span className="text-[13px] leading-5 text-second">{o.aide}</span></span>
              </label>
            ))}
          </fieldset>
          <div className="flex flex-col gap-2">
            <label htmlFor="avis-commentaire" className="text-[15px] font-semibold">Commentaire <span className="font-normal text-discret">(facultatif)</span></label>
            <textarea id="avis-commentaire" rows={4} value={commentaire} onChange={(e) => setCommentaire(e.target.value)}
              placeholder="Ce qui vous a convaincu, ou ce qui vous fait douter…"
              className="champ box-border w-full resize-y px-3 py-2.5 text-sm leading-[22px] text-texte" />
          </div>
          <p className="m-0 text-[13px] leading-5 text-discret">« Je ne sais pas » est une réponse utile : l'alerte passe « À trancher » et un autre analyste la reprend.</p>
          {m.error && <p className="m-0 text-sm text-[#7A4B00]">{(m.error as Error).message}</p>}
        </>
      )}
    </Panneau>
  );
}

function Suivi({ f }: { f: TFiche }) {
  const { session, profil } = useCtx();
  const qc = useQueryClient();
  const m = useMutation({
    mutationFn: (analyste: string | null) => api.post(`/api/assigner/${f.id}`, { analyste }),
    onSuccess: () => qc.invalidateQueries(),
  });
  const lecteur = session?.moi?.role === "Lecteur";
  return (
    <Carte className="flex flex-col gap-3.5 px-6 py-5">
      <h2 className="m-0 text-xl leading-7 font-bold">Suivi de l'alerte</h2>
      <div className="flex flex-col gap-1">
        <span className="text-[13px] text-discret">Assignée à</span>
        {profil && !lecteur ? (
          <select value={f.suivi.assigne ?? ""} disabled={m.isPending} onChange={(e) => m.mutate(e.target.value || null)}
            className="champ h-10 cursor-pointer px-3 text-sm text-texte">
            <option value="">Personne</option>
            {session?.equipe.filter((x) => x.role !== "Lecteur").map((x) => <option key={x.id} value={x.id}>{x.id === profil ? `${x.nom} (vous)` : x.nom}</option>)}
          </select>
        ) : <span className="text-sm">{f.suivi.assigne_nom ?? "Personne"}</span>}
        {m.error && <span className="text-[13px] text-[#7A4B00]">{(m.error as Error).message}</span>}
      </div>
      <div className="flex flex-col gap-1"><span className="text-[13px] text-discret">Signalée le</span><span className="text-sm">{dateHeure(f.signale_le)}</span></div>
      <div className="flex flex-col gap-1">
        <span className="text-[13px] text-discret">Avis de l'équipe</span>
        {f.avis.length === 0 ? <span className="text-sm">Pas encore d'avis</span> : (
          <ul className="m-0 flex list-none flex-col gap-2 p-0 text-sm">
            {f.avis.map((a) => (
              <li key={a.id} className="flex flex-col">
                <span><strong className="font-semibold">{a.analyste_nom}</strong> : {a.verdict_libelle}</span>
                <span className="text-[13px] text-discret">{dateHeure(a.le)}{a.commentaire ? ` · « ${a.commentaire} »` : ""}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Carte>
  );
}

export default function Fiche() {
  const { "*": id = "" } = useParams();
  const { session, profil } = useCtx();
  const [avisOuvert, setAvisOuvert] = useState(false);
  const nav = useNavigate();
  const { data: f, error, isLoading } = useQuery({ queryKey: ["fiche", id, profil], queryFn: () => api.get<TFiche>(`/api/comptes/${id}`) });
  const lecteur = session?.moi?.role === "Lecteur";
  const suivante = async () => {
    const r = await api.get<{ id: string | null }>(`/api/alertes/prochaine?apres=${encodeURIComponent(id)}`);
    nav(r.id ? lienCompte(r.id) : "/alertes");
  };
  return (
    <Page className="gap-5 pt-6">
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <FilAriane etapes={[{ lib: "Accueil", vers: "/" }, { lib: "Alertes", vers: "/alertes" }, { lib: f ? arobase(f.pseudo, f.plateforme) : "…" }]} />
        <button onClick={suivante} className="cursor-pointer border-0 bg-transparent p-0 text-sm font-medium text-accent hover:text-accent-fonce">Alerte suivante →</button>
      </div>
      {isLoading && <Chargement />}
      {error && <Erreur erreur={error} />}
      {f && (
        <div className="flex flex-wrap items-start gap-6">
          <div className="flex min-w-0 flex-[999_1_560px] flex-col gap-5">
            <Carte aria-labelledby="titre-compte">
              <BandeauFiche />
              <div className="grid grid-cols-1 items-end gap-6 px-4 pb-7 sm:px-8 md:grid-cols-[minmax(0,1fr)_auto]">
                <div className="flex min-w-0 flex-col gap-3">
                  <span className="-mt-12 box-border flex h-24 w-24 items-center justify-center rounded-full border-4 border-white bg-[#FAF0F9] text-[30px] font-semibold text-[#7E3A76]">
                    {(f.nom || f.pseudo).replace(/[^\p{L}\p{N} ]/gu, "").split(" ").filter(Boolean).slice(0, 2).map((m) => m[0]).join("").toUpperCase() || "?"}
                  </span>
                  <div>
                    <h1 id="titre-compte" className="m-0 text-[28px] leading-9 font-bold tracking-[-0.01em] break-words sm:text-[36px] sm:leading-[44px]">{f.nom || f.pseudo}</h1>
                    <div className="mt-1 flex flex-wrap items-center gap-2.5 text-[15px] text-second">
                      {arobase(f.pseudo, f.plateforme)}<BadgePlateforme plateforme={f.plateforme} /><Etiquette etiquette={f.etiquette} />
                    </div>
                    {f.description && <p className="m-0 mt-2 max-w-[560px] text-sm leading-[22px] text-second">{f.description}</p>}
                  </div>
                  <div className="flex flex-wrap gap-x-5 gap-y-1.5 text-sm text-second">
                    {f.cree_le && <span>Compte créé le <strong className="font-semibold text-texte">{date(f.cree_le)}</strong></span>}
                    <span><strong className="font-semibold text-texte">{nombre(f.abonnes)}</strong> abonnés</span>
                    <span><strong className="font-semibold text-texte">{nombre(f.n_publications_plateforme ?? f.n_publications)}</strong> publications</span>
                  </div>
                </div>
                <div className="flex flex-col items-start gap-2.5 md:items-end">
                  <BadgeStatut statut={f.suivi.statut} />
                  {!lecteur && (
                    <Bouton variante="primaire" taille="lg" onClick={() => setAvisOuvert(true)} disabled={!profil}>
                      {f.mon_avis ? "Modifier mon avis" : "Donner mon avis"}
                    </Bouton>
                  )}
                  <span className="text-[13px] leading-5 text-discret md:max-w-[220px] md:text-right">
                    {!profil ? "Choisissez votre profil (en haut de la page) pour donner votre avis."
                      : f.mon_avis ? `Votre avis : ${f.mon_avis.verdict_libelle}` : "L'outil donne des indices. Vous décidez."}
                  </span>
                </div>
              </div>
            </Carte>

            <Carte className="flex flex-col gap-4 px-4 pt-6 pb-7 sm:px-8" aria-labelledby="titre-raisons">
              <div>
                <h2 id="titre-raisons" className="m-0 text-[22px] leading-7 font-bold">Pourquoi ce compte est signalé</h2>
                <p className="m-0 mt-1 text-sm leading-[22px] text-second">
                  {f.raisons.length === 0 ? "Aucune règle déclenchée : ce compte est retenu par les autres méthodes (voir Détails techniques)."
                    : `${Math.min(MAX_RAISONS, f.raisons.length)} raison${f.raisons.length > 1 ? "s" : ""}${f.raisons.length > MAX_RAISONS ? " principales" : ""}, chacune avec sa preuve et sa source. Ce sont des indices : c'est vous qui décidez.`}
                </p>
              </div>
              {f.raisons.slice(0, MAX_RAISONS).map((r, i) => <CarteRaison key={r.regle} r={r} n={i + 1} />)}
            </Carte>

            <PreuveVisuelle f={f} />
            <SectionsRepliees f={f} />
          </div>

          <aside aria-label="Suivi" className="flex flex-[1_1_280px] flex-col gap-5">
            <Suivi f={f} />
            {f.groupe && (
              <Carte className="flex flex-col gap-2.5 px-6 py-5">
                <h2 className="m-0 text-xl leading-7 font-bold">Groupe suspect</h2>
                <span className="text-sm leading-[22px]">{f.groupe.n_comptes} comptes qui agissent ensemble, dont {f.groupe.n_alertes} en alerte.</span>
                <span className="text-[13px] leading-5 text-discret">{f.groupe.pourquoi.split(";")[0]}{f.groupe.pourquoi.includes(";") ? "…" : ""}</span>
                <Link to={`/reseau?compte=${encodeURIComponent(f.id)}`} className="text-sm font-medium">Voir dans le réseau</Link>
              </Carte>
            )}
            {f.etiquette !== null && f.source_etiquette && (
              <Carte className="flex flex-col gap-2.5 px-6 py-5">
                <h2 className="m-0 text-xl leading-7 font-bold">Vérification existante</h2>
                <span className="text-sm leading-[22px]">{f.etiquette === 1 ? "Ce compte est déjà confirmé comme bot de la campagne." : "Ce compte est déjà vérifié comme humain."}</span>
                <span className="text-[13px] leading-5 break-words text-discret">Source : {f.source_etiquette}</span>
              </Carte>
            )}
          </aside>
          <PanneauAvis key={`${f.id}-${avisOuvert}`} f={f} ouvert={avisOuvert} onFermer={() => setAvisOuvert(false)} />
        </div>
      )}
    </Page>
  );
}
