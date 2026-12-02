// Preuves : galerie des images et vidéos des comptes signalés (une carte par fichier identique) ; au clic,
// l'image en grand et les comptes qui l'ont publiée. Second onglet : les captures publiées par les experts.
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, lienCompte, urlMedia } from "../lib/api";
import { useCtx } from "../lib/contexte";
import { arobase, date, dateHeure, nomPlateforme } from "../lib/format";
import type { CompteResume, LectureIA } from "../lib/types";
import { BadgePlateforme, BandeauTitre, Chargement, Erreur, MentionIA, Page, Panneau, Segmente } from "../components/ui";

interface MediaGalerie { id: string; type: "video" | "image"; plateforme: string; n_comptes: number; auteur: string; auteur_plateforme?: string; date: string | null; texte_lu: string | null }
interface Reference { fichier: string; source: string; date: string; operation: string; contenu: string }
interface DetailMedia {
  id: string; type: "video" | "image"; n_comptes: number; texte_lu: string | null; voix: string | null; texte_post: string | null;
  lecture_ia: LectureIA | null; publications: { compte: CompteResume; post: string; date: string | null }[];
}

const Lecture = () => (
  <span className="absolute top-1/2 left-1/2 -mt-5 -ml-5 flex h-10 w-10 items-center justify-center rounded-full bg-white">
    <svg width="14" height="14" viewBox="0 0 24 24" aria-hidden><path d="M8 5v14l11-7z" fill="#3A3A3A" /></svg>
  </span>
);

function Detail({ id, onFermer }: { id: string; onFermer: () => void }) {
  const { data: m, error } = useQuery({ queryKey: ["preuve", id], queryFn: () => api.get<DetailMedia>(`/api/preuves/${encodeURIComponent(id)}`) });
  const premier = m?.publications[0];
  return (
    <Panneau ouvert onFermer={onFermer} largeur={560}
      titre={m ? `${m.type === "video" ? "Vidéo" : "Image"} publiée par ${m.n_comptes} compte${m.n_comptes > 1 ? "s" : ""}` : "Chargement…"}
      sous={premier ? `Première publication : ${arobase(premier.compte.pseudo, premier.compte.plateforme)}, ${dateHeure(premier.date)}` : undefined}>
      {error && <Erreur erreur={error} />}
      {m && (
        <>
          <div className="h-[300px] overflow-hidden border border-bord bg-grille">
            {m.type === "video"
              ? <video src={urlMedia(m.id)} poster={urlMedia(m.id, true)} controls className="h-full w-full bg-[#161616] object-contain" />
              : <img src={urlMedia(m.id)} alt="Média en grand" className="h-full w-full object-contain" />}
          </div>
          {(m.texte_lu || m.voix) && (
            <div className="flex flex-col gap-2 text-sm leading-[22px]">
              {m.texte_lu && <div><div className="text-[13px] font-medium text-second">Texte lu à l'écran</div><div className="line-clamp-5">{m.texte_lu}</div></div>}
              {m.voix && <div><div className="text-[13px] font-medium text-second">Voix transcrite</div><div className="line-clamp-4">{m.voix}</div></div>}
            </div>
          )}
          {m.lecture_ia?.resume && (
            <div className="flex flex-col gap-2 bg-page px-4 py-3 text-sm leading-[22px]"><MentionIA /><span>{m.lecture_ia.resume}</span></div>
          )}
          <div className="flex flex-col gap-2">
            <h3 className="m-0 text-[15px] font-semibold">Publiée par {m.n_comptes} compte{m.n_comptes > 1 ? "s" : ""}</h3>
            <div className="overflow-hidden border border-bord">
              {m.publications.map((p, i) => {
                const contenu = (
                  <>
                    <span className="min-w-0 flex-1 truncate text-sm font-semibold">{arobase(p.compte.pseudo, p.compte.plateforme)}
                      {p.compte.alerte && <span className="ml-2 text-xs font-medium text-accent">signalé</span>}</span>
                    {i === 0 && <span className="rounded-[16px] bg-accent-clair px-2 py-0.5 text-xs font-bold text-accent">En premier · {date(p.date, false)}</span>}
                    {i > 0 && <span className="text-xs text-discret tabular">{date(p.date, false)}</span>}
                    <BadgePlateforme plateforme={p.compte.plateforme} petit />
                  </>
                );
                return p.compte.retenu
                  ? <Link key={p.compte.id} to={lienCompte(p.compte.id)} className="flex items-center gap-3 border-b border-grille px-4 py-3 !text-texte no-underline last:border-b-0 hover:bg-survol">{contenu}</Link>
                  : <a key={p.compte.id} href={p.post} target="_blank" rel="noreferrer" title="Compte sans fiche : s'ouvre sur la plateforme d'origine, dans un nouvel onglet"
                      className="flex items-center gap-3 border-b border-grille px-4 py-3 !text-texte no-underline last:border-b-0 hover:bg-survol">{contenu}<span aria-hidden className="text-discret">↗</span></a>;
              })}
            </div>
            <p className="m-0 text-[13px] text-discret">Ces comptes ont publié exactement le même fichier. Les comptes marqués ↗ n'ont pas de fiche : le lien ouvre leur publication sur la plateforme d'origine.</p>
          </div>
        </>
      )}
    </Panneau>
  );
}

export default function Preuves() {
  const { plateforme } = useCtx();
  const [params, setParams] = useSearchParams();
  const [vue, setVue] = useState<"medias" | "experts">("medias");
  const ouvert = params.get("media");
  const filtre = params.get("q") ?? "";
  const { data, error, isLoading } = useQuery({
    queryKey: ["preuves", plateforme, filtre], queryFn: () => api.get<{ medias: MediaGalerie[]; total: number; references: Reference[] }>(`/api/preuves?plateforme=${plateforme}&q=${encodeURIComponent(filtre)}`),
  });
  const ouvrir = (id: string | null) => setParams({ ...(filtre ? { q: filtre } : {}), ...(id ? { media: id } : {}) });
  return (
    <>
    <BandeauTitre rubrique="preuves" titre="Preuves" ariane={[{ lib: "Accueil", vers: "/" }, { lib: "Preuves" }]}
      sous={vue === "medias" ? "Les images et vidéos des comptes signalés. Cliquez sur l'une d'elles pour voir qui l'a publiée." : "Les captures publiées par les experts, qui servent de référence à la recherche par l'image."}
      actions={data && <Segmente label="Galerie" valeur={vue} onChange={setVue}
        options={[{ val: "medias", lib: `Médias signalés (${data.total})` }, { val: "experts", lib: `Captures d'experts (${data.references.length})` }]} />} />
    <Page>
      {isLoading && <Chargement />}
      {error && <Erreur erreur={error} />}
      {data && vue === "medias" && (
        <>
          <div className="flex flex-wrap items-center gap-3 text-sm text-second">
            {data.total} média{data.total > 1 ? "s" : ""} distinct{data.total > 1 ? "s" : ""} · {plateforme === "toutes" ? "toutes les plateformes" : `plateforme ${nomPlateforme(plateforme)}`} · les plus partagés d'abord
            {filtre && <span className="inline-flex items-center gap-2 rounded-[16px] bg-accent-clair px-3 py-0.5 font-bold text-accent">
              texte lu à l'écran contenant « {filtre} »
              <button aria-label="Retirer le filtre" onClick={() => setParams({})} className="cursor-pointer border-0 bg-transparent p-0 text-accent">×</button></span>}
          </div>
          <div className="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),1fr))]">
            {data.medias.map((m) => (
              <button key={m.id} onClick={() => ouvrir(m.id)}
                className="flex cursor-pointer flex-col overflow-hidden border border-bord bg-surface p-0 text-left text-texte hover:bg-page">
                <span className="relative block h-[168px] w-full bg-grille">
                  <img src={urlMedia(m.id, true)} alt="" loading="lazy" className="h-full w-full object-cover" onError={(e) => (e.currentTarget.style.visibility = "hidden")} />
                  {m.type === "video" && <Lecture />}
                </span>
                <span className="flex flex-col gap-2 px-3.5 pt-3 pb-3.5">
                  <span className="line-clamp-2 text-sm leading-5 font-semibold">
                    {m.type === "video" ? "Vidéo" : "Image"}{m.texte_lu ? ` · « ${m.texte_lu.split(" · ")[0].slice(0, 70)} »` : ""}
                  </span>
                  <span className="flex items-center gap-2 text-[13px] text-second">
                    <BadgePlateforme plateforme={m.plateforme} petit />{m.n_comptes > 1 ? `${m.n_comptes} comptes, d'abord ` : "par "}{arobase(m.auteur, m.auteur_plateforme ?? m.plateforme)}
                  </span>
                </span>
              </button>
            ))}
          </div>
          {data.medias.length === 0 && (
            <div className="border border-bord bg-surface px-5 py-12 text-center text-[15px] text-second">Aucune image signalée sur cette plateforme.</div>
          )}
        </>
      )}
      {data && vue === "experts" && (
        <div className="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr))]">
          {data.references.map((r) => (
            <figure key={r.fichier} className="m-0 flex flex-col overflow-hidden border border-bord bg-surface">
              <a href={`/api/references/${r.fichier}`} target="_blank" rel="noreferrer" className="block h-[220px] bg-grille">
                <img src={`/api/references/${r.fichier}`} alt={r.contenu} loading="lazy" className="h-full w-full object-cover" />
              </a>
              <figcaption className="flex flex-col gap-1 px-4 py-3 text-sm">
                <span className="font-semibold">{r.operation}</span>
                <span className="leading-[22px] text-second">{r.contenu}</span>
                <span className="text-[13px] text-discret">{date(r.date)} · <a href={r.source} target="_blank" rel="noreferrer">source</a></span>
              </figcaption>
            </figure>
          ))}
        </div>
      )}
      {ouvert && <Detail id={ouvert} onFermer={() => ouvrir(null)} />}
    </Page>
    </>
  );
}
