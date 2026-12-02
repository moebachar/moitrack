// Opérations : des cartes (date, nom, cible, comptes liés) ; au clic, une page courte qui se lit comme un article.
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, lienCompte } from "../lib/api";
import { arobase, date, dateHeure } from "../lib/format";
import type { OperationDetail, OperationResume } from "../lib/types";
import { Avatar, BadgePlateforme, BandeauTitre, Carte, Chargement, Chevron, Erreur, Fleche, Page, Segmente, Tag } from "../components/ui";
import { PictoTheme, REPEREE, themeDe } from "../components/Pictos";

const themeOp = (o: { type: string; cible: string; recit: string }) => (o.type === "detectee" ? REPEREE : themeDe(`${o.cible} ${o.recit}`));

function CarteOp({ o }: { o: OperationResume }) {
  const t = themeOp(o);
  return (
    <Link to={`/operations/${o.id}`} className="flex flex-col gap-2 overflow-hidden border border-bord bg-surface pb-6 text-left !text-texte no-underline shadow-[inset_0_-4px_0_#1F2D8F] hover:bg-page">
      <span className="mb-2 flex h-[136px] items-center justify-center" style={{ background: t.tint }}><PictoTheme theme={t} /></span>
      <Tag fond={t.tint} texte={t.ink} className="mx-5 sm:mx-6">{t.nom}</Tag>
      <span className="px-5 text-[13px] text-discret sm:px-6">{date(o.date)}{o.type === "documentee" && o.plateformes?.length ? ` · ${o.plateformes.join(", ")}` : ""}</span>
      <span className="line-clamp-3 px-5 text-xl leading-7 font-bold text-accent sm:px-6">{o.titre}</span>
      <span className="line-clamp-2 px-5 text-sm leading-[22px] text-second sm:px-6">{o.type === "documentee" ? o.recit : o.sous_titre}</span>
      <span className="mx-5 mt-1.5 border-t border-grille pt-3 text-sm text-second tabular sm:mx-6">
        {o.type === "documentee"
          ? <>{o.captures?.length ? <><strong className="font-semibold text-texte">{o.captures.length}</strong> capture{o.captures.length > 1 ? "s" : ""} d'experts</> : "Documentée par Antibot4Navalny"}</>
          : <>1 auteur + <strong className="font-semibold text-texte">{o.n_reprises}</strong> compte{(o.n_reprises ?? 0) > 1 ? "s" : ""} qui l'ont repris</>}
      </span>
      <Fleche className="mr-5 self-end sm:mr-6" />
    </Link>
  );
}

export function Operations() {
  const [type, setType] = useState<"documentees" | "detectees">("documentees");
  const { data, error, isLoading } = useQuery({
    queryKey: ["operations"], queryFn: () => api.get<{ documentees: OperationResume[]; detectees: OperationResume[] }>("/api/operations"),
  });
  const liste = data?.[type] ?? [];
  return (
    <>
    <BandeauTitre rubrique="operations" titre="Opérations" ariane={[{ lib: "Accueil", vers: "/" }, { lib: "Opérations" }]}
      sous={type === "documentees"
        ? `${data?.documentees.length ?? "…"} opérations documentées par les experts en 2026. Ouvrez une carte pour lire son récit.`
        : "Publications poussées par plusieurs comptes en même temps, repérées par l'outil dans la dernière analyse."}
      actions={data && <Segmente label="Type d'opérations" valeur={type} onChange={setType}
        options={[{ val: "documentees", lib: `Documentées (${data.documentees.length})` }, { val: "detectees", lib: `Repérées par l'outil (${data.detectees.length})` }]} />} />
    <Page>
      {isLoading && <Chargement />}
      {error && <Erreur erreur={error} />}
      <div className="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr))]">
        {liste.map((o) => <CarteOp key={o.id} o={o} />)}
      </div>
    </Page>
    </>
  );
}

export function Operation() {
  const { id = "" } = useParams();
  const { data: o, error, isLoading } = useQuery({ queryKey: ["operation", id], queryFn: () => api.get<OperationDetail>(`/api/operations/${id}`) });
  return (
    <Page>
      {isLoading && <Chargement />}
      {error && <Erreur erreur={error} />}
      {o && (
        <article className="mx-auto flex w-full max-w-[720px] flex-col gap-8">
          <div className="flex flex-col gap-3.5">
            <Link to="/operations" className="flex items-center gap-1.5 self-start text-sm font-medium no-underline"><Chevron sens="gauche" />Toutes les opérations</Link>
            <div className="flex h-[180px] items-center justify-center" style={{ background: themeOp(o).tint }}><PictoTheme theme={themeOp(o)} taille={128} /></div>
            <div className="flex flex-wrap items-center gap-3">
              <Tag fond={themeOp(o).tint} texte={themeOp(o).ink}>{themeOp(o).nom}</Tag>
              <span className="text-sm text-discret">{date(o.date)} · {o.type === "documentee" ? `documentée par Antibot4Navalny (${o.moi})` : "repérée par l'outil"}</span>
            </div>
            <h1 className="m-0 text-[28px] leading-9 font-bold tracking-[-0.01em] break-words sm:text-[36px] sm:leading-[44px]">{o.titre}</h1>
            <div className="text-[15px] text-second">
              {o.type === "documentee"
                ? <>Plateformes : <strong className="font-semibold text-texte">{o.plateformes?.join(", ")}</strong></>
                : <>{o.sous_titre} · {o.cible}</>}
            </div>
          </div>

          <section className="flex flex-col gap-2.5">
            <h2 className="m-0 text-[22px] leading-7 font-bold">{o.type === "documentee" ? "Le récit" : "La publication poussée"}</h2>
            <p className="m-0 text-[17px] leading-[29px] whitespace-pre-line">{o.recit}</p>
            {o.lien && <a href={o.lien} target="_blank" rel="noreferrer" className="text-sm font-medium">
              {o.type === "documentee" ? "Lire la source (publication de l'expert)" : "Ouvrir la publication"}</a>}
            {o.type === "detectee" && (
              <p className="m-0 text-sm leading-[22px] text-second">
                {o.publication?.date ? `Publiée le ${dateHeure(o.publication.date)}. ` : ""}Reprise par {o.comptes.length - 1} compte{o.comptes.length > 2 ? "s" : ""} en réponse à des cibles.
              </p>
            )}
          </section>

          {o.type === "documentee" && (!o.captures || o.captures.length === 0) && (
            <section className="flex flex-col gap-2">
              <h2 className="m-0 text-[22px] leading-7 font-bold">Captures publiées par les experts</h2>
              <p className="m-0 border border-bord bg-surface px-4 py-3 text-sm text-second">
                Aucune capture enregistrée pour cette opération. Le récit ci-dessus vient de la publication de l'expert (lien « Lire la source »).
              </p>
            </section>
          )}
          {o.captures && o.captures.length > 0 && (
            <section className="flex flex-col gap-3">
              <h2 className="m-0 text-[22px] leading-7 font-bold">Captures publiées par les experts</h2>
              {o.captures.map((c) => (
                <figure key={c.fichier} className="m-0 flex flex-col gap-2">
                  <img src={`/api/references/${c.fichier}`} alt={c.contenu} loading="lazy" className="w-full border border-bord bg-grille" />
                  <figcaption className="text-sm text-second">{c.contenu}</figcaption>
                </figure>
              ))}
            </section>
          )}

          {o.medias_imites && o.medias_imites.length > 0 && (
            <section className="flex flex-col gap-2.5">
              <h2 className="m-0 text-[22px] leading-7 font-bold">Médias imités</h2>
              <div className="flex flex-wrap gap-2">
                {o.medias_imites.map((m) => (
                  <span key={m.nom} className="inline-flex items-center gap-2 rounded-[16px] bg-puce px-3.5 py-1.5 text-sm">
                    {m.nom}<span className="text-discret">{m.n} vidéo{m.n > 1 ? "s" : ""}</span></span>
                ))}
              </div>
            </section>
          )}

          {o.comptes.length > 0 && (
            <section className="flex flex-col gap-2.5">
              <div className="flex flex-wrap items-baseline justify-between gap-2"><h2 className="m-0 text-[22px] leading-7 font-bold">Comptes liés</h2>
                <span className="text-sm text-discret">{o.comptes.length} compte{o.comptes.length > 1 ? "s" : ""}</span></div>
              <Carte className="overflow-hidden">
                {o.comptes.map((c, i) => {
                  const ligne = (
                    <>
                      <Avatar texte={c.nom || c.pseudo} />
                      <span className="min-w-0 flex-1 truncate text-sm font-semibold">{arobase(c.pseudo, c.plateforme)}
                        <span className="ml-2 font-normal text-discret">{i === 0 ? "a publié" : "a repris"}{c.alerte ? " · signalé" : ""}</span></span>
                      <BadgePlateforme plateforme={c.plateforme} />
                    </>
                  );
                  return c.retenu ? (
                    <Link key={c.id} to={lienCompte(c.id)} className="flex items-center gap-3 border-b border-grille px-4 py-3 !text-texte no-underline last:border-b-0 hover:bg-survol sm:px-5">{ligne}</Link>
                  ) : (
                    <div key={c.id} className="flex items-center gap-3 border-b border-grille px-4 py-3 last:border-b-0 sm:px-5">{ligne}</div>
                  );
                })}
              </Carte>
            </section>
          )}
          {o.type === "documentee" && (
            <p className="m-0 text-[13px] leading-5 text-discret">
              Les comptes de nos données ne sont rattachés à une opération documentée que par une preuve exacte (même vidéo, même phrase-type) :
              voir la recherche par l'image dans Preuves et les raisons de chaque fiche.
            </p>
          )}
        </article>
      )}
    </Page>
  );
}
