// IA : questions en français sur les données et synthèses prêtes. IA locale (Qwen3-8B via Ollama) ;
// chaque phrase renvoie à ses sources ; mention constante « Suggestion de l'IA, à vérifier ».
import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, urlMedia } from "../lib/api";
import { dateHeure } from "../lib/format";
import type { ReponseIA } from "../lib/types";
import { Bouton, Carte, IconeInfo, MentionIA, Page, Renvoi, TitrePage, cn } from "../components/ui";

const EXEMPLES = [
  { q: "Résume l'opération du 26 novembre", sous: "à propos des opérations documentées" },
  { q: "Quels comptes relaient des vidéos aux couleurs du Monde ?", sous: "à propos des preuves" },
  { q: "Quels comptes agissent en groupe, et pourquoi ?", sous: "à propos du réseau" },
];

function Document({ r, titre }: { r: ReponseIA; titre?: string }) {
  if (r.erreur) {
    return (
      <Carte className="flex items-start gap-3 px-6 py-5 text-[15px] leading-6 text-second">
        <IconeInfo taille={18} /><span>{r.erreur}</span>
      </Carte>
    );
  }
  const phrases = r.phrases ?? [];
  const sources = r.sources ?? [];
  const lien = (n: number) => sources.find((s) => s.n === n)?.lien;
  return (
    <article aria-label={titre ?? "Réponse de l'IA"} className="flex flex-col gap-5 rounded-lg border border-bord bg-surface px-7 py-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        {r.titre ? <div><h2 className="m-0 text-xl leading-7 font-semibold">{r.titre}</h2>{r.sous && <div className="mt-0.5 text-sm text-discret">{r.sous}</div>}</div>
          : <span className="text-sm font-semibold text-second">Réponse</span>}
        <MentionIA />
      </div>
      {r.media && (
        <div className="h-[220px] max-w-[420px] overflow-hidden rounded-lg border border-bord bg-[#1A1D21]">
          <video src={urlMedia(r.media)} poster={urlMedia(r.media, true)} controls preload="none" className="h-full w-full object-contain" />
        </div>
      )}
      {r.champs && r.champs.length > 0 && (
        <dl className="m-0 grid grid-cols-[180px_minmax(0,1fr)] overflow-hidden rounded-lg border border-bord">
          {r.champs.map((c) => (
            <div key={c.nom} className="contents">
              <dt className="border-b border-bord bg-page px-4 py-3 text-[13px] font-medium text-second">{c.nom}</dt>
              <dd className="m-0 border-b border-bord px-4 py-3 text-[15px] leading-[22px]">{c.valeur}</dd>
            </div>
          ))}
        </dl>
      )}
      <ul className="m-0 flex list-disc max-w-[780px] flex-col gap-2.5 pl-5 text-base leading-[26px]">
        {phrases.map((p, i) => (
          <li key={i}><span>{p.texte}</span>{p.sources.map((n) => <Renvoi key={n} n={n} vers={lien(n)} />)}</li>
        ))}
      </ul>
      {sources.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 className="m-0 text-sm font-semibold">Sources <span className="font-medium text-discret">· {sources.length} source{sources.length > 1 ? "s" : ""}</span></h3>
          <div className="rounded-lg border border-bord p-1">
            {sources.map((s) => (
              <Link key={s.n} to={s.lien} className="grid grid-cols-[24px_104px_minmax(0,1fr)_auto] items-center gap-3 rounded-md px-3 py-2.5 no-underline hover:bg-survol">
                <span className="flex h-5 w-5 items-center justify-center rounded bg-accent-clair text-[11px] font-semibold text-accent">{s.n}</span>
                <span className="text-[13px] text-discret">{s.type}</span>
                <span className="truncate text-sm font-medium text-accent">{s.titre}</span>
                <span className="text-[13px] whitespace-nowrap text-discret">{s.detail}</span>
              </Link>
            ))}
          </div>
        </div>
      )}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-grille pt-3.5 text-[13px] text-discret">
        <span>Générée en local{r.genere_le ? ` le ${dateHeure(r.genere_le)}` : ""} · à partir des données du dernier passage</span>
        {r.suffisant === false && <span>Les données ne suffisent pas pour répondre complètement.</span>}
      </div>
    </article>
  );
}

export default function IA() {
  const [texte, setTexte] = useState("");
  const [posee, setPosee] = useState<string | null>(null);
  const [synth, setSynth] = useState<string | null>(null);
  const etat = useQuery({ queryKey: ["ia-etat"], queryFn: () => api.get<{ disponible: boolean; modele: string; message: string | null }>("/api/ia/etat"), refetchInterval: 30000 });
  const liste = useQuery({ queryKey: ["ia-syntheses"], queryFn: () => api.get<{ syntheses: { cle: string; titre: string; desc: string; prete: boolean }[] }>("/api/ia/syntheses") });
  const question = useMutation({ mutationFn: (q: string) => api.post<ReponseIA>("/api/ia/question", { question: q }) });
  const synthese = useMutation({
    mutationFn: ({ cle, refaire }: { cle: string; refaire?: boolean }) => api.post<ReponseIA>(`/api/ia/syntheses/${cle}${refaire ? "?refaire=true" : ""}`),
    onSuccess: () => liste.refetch(),
  });

  const poser = (q: string) => {
    const t = q.trim();
    if (!t) return;
    setSynth(null); setPosee(t); setTexte("");
    question.mutate(t);
  };
  const lire = (cle: string) => { setPosee(null); setSynth(cle); synthese.mutate({ cle }); };
  const indisponible = etat.data && !etat.data.disponible;
  const enCours = question.isPending || synthese.isPending;

  return (
    <Page className="gap-5">
      <TitrePage titre="Questions et synthèses" sous="Posez une question en français sur les données. Chaque réponse cite ses sources."
        droite={
          <span className="inline-flex h-8 items-center gap-2 rounded-full border border-bord bg-surface px-3 text-[13px] text-second">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></svg>
            IA locale ({etat.data?.modele ?? "…"}) : les données restent sur cette machine
          </span>} />
      <div role="note" className="flex items-center gap-2.5 rounded-md bg-note px-3.5 py-2.5 text-sm leading-[22px] text-second">
        <IconeInfo taille={16} /><span>Les réponses et les synthèses sont des suggestions de l'IA, à vérifier avant toute décision.</span>
      </div>
      {indisponible && (
        <div className="rounded-md border border-bord bg-surface px-4 py-3 text-sm leading-[22px] text-second">
          <strong className="font-semibold text-texte">IA indisponible.</strong> {etat.data?.message} Le reste de la plateforme fonctionne normalement.
        </div>
      )}

      <div className="flex flex-wrap items-start gap-6">
        <div className="flex min-w-0 flex-[999_1_640px] flex-col gap-5">
          <Carte className="flex flex-col gap-3 px-5 py-4">
            <label htmlFor="question-ia" className="text-sm font-semibold">Votre question</label>
            <textarea id="question-ia" rows={2} value={texte} onChange={(e) => setTexte(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); if (!enCours) poser(texte); } }}
              placeholder="Par exemple : Pourquoi ce compte est-il signalé ?"
              className="box-border w-full resize-y rounded-md border border-bord-fort px-3 py-2.5 text-[15px] leading-6 text-texte" />
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="text-[13px] text-discret">Entrée pour envoyer · Maj + Entrée pour aller à la ligne</span>
              <Bouton variante="primaire" disabled={!texte.trim() || enCours || !!indisponible} onClick={() => poser(texte)}>Envoyer</Bouton>
            </div>
          </Carte>

          {!posee && !synth && (
            <div className="flex flex-col gap-2.5">
              <div className="text-sm font-medium text-second">Exemples de questions</div>
              <div className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(240px,1fr))]">
                {EXEMPLES.map((e) => (
                  <button key={e.q} disabled={!!indisponible} onClick={() => poser(e.q)}
                    className="flex cursor-pointer flex-col gap-1 rounded-lg border border-bord bg-surface px-4 py-3.5 text-left text-texte hover:border-accent disabled:cursor-not-allowed disabled:opacity-60">
                    <span className="text-[15px] leading-[22px] font-medium">« {e.q} »</span>
                    <span className="text-[13px] text-discret">{e.sous}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {posee && (
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="flex flex-col gap-1.5"><span className="text-[13px] text-discret">Votre question</span>
                <span className="text-[19px] leading-7 font-semibold">{posee}</span></div>
              <Bouton onClick={() => { setPosee(null); question.reset(); }}>Nouvelle question</Bouton>
            </div>
          )}
          {enCours && (
            <Carte className="flex flex-col gap-3 px-6 py-5">
              <div className="text-sm text-second">Recherche dans les fiches, les preuves et les opérations, puis rédaction par l'IA locale… (jusqu'à une minute)</div>
              <div className="h-1 overflow-hidden rounded-full bg-grille"><div className="barre-charge h-1 w-2/5 rounded-full bg-accent" /></div>
            </Carte>
          )}
          {posee && question.data && <Document r={question.data} />}
          {posee && question.error && <Document r={{ erreur: (question.error as Error).message }} />}
          {synth && synthese.data && (
            <>
              <Document r={synthese.data} titre={synthese.data.titre} />
              {synth !== "video" && !synthese.data.erreur && (
                <div><Bouton taille="sm" disabled={enCours} onClick={() => synthese.mutate({ cle: synth, refaire: true })}>Refaire cette synthèse</Bouton></div>
              )}
            </>
          )}
          {synth && synthese.error && <Document r={{ erreur: (synthese.error as Error).message }} />}
        </div>

        <aside aria-labelledby="titre-syntheses" className="flex min-w-0 flex-[1_1_320px] flex-col gap-3">
          <div>
            <h2 id="titre-syntheses" className="m-0 text-base leading-6 font-semibold">Synthèses prêtes</h2>
            <p className="m-0 mt-0.5 text-sm leading-[22px] text-second">Faites une fois par passage, puis gardées.</p>
          </div>
          {liste.data?.syntheses.map((s) => {
            const actif = synth === s.cle;
            return (
              <button key={s.cle} aria-pressed={actif} disabled={enCours} onClick={() => lire(s.cle)}
                className={cn("flex cursor-pointer flex-col gap-1 rounded-lg border px-[18px] py-4 text-left text-texte disabled:cursor-wait",
                  actif ? "border-accent bg-accent-clair" : "border-bord bg-surface hover:border-accent")}>
                <span className="text-[15px] leading-[22px] font-semibold">{s.titre}</span>
                <span className="text-sm leading-[21px] text-second">{s.desc}</span>
                <span className="text-xs text-discret">{s.prete ? "Prête" : "À générer (environ une minute)"}</span>
              </button>
            );
          })}
          <div className="mt-2 flex flex-col gap-2 rounded-lg border border-bord bg-surface px-[18px] py-4">
            <div className="text-sm font-semibold">Comment l'IA répond</div>
            <ul className="m-0 flex list-disc flex-col gap-1 pl-[18px] text-sm leading-[22px] text-second">
              <li>Elle cherche seulement dans les données de moitrack.</li>
              <li>Chaque phrase renvoie à une source ; un renvoi inventé est retiré automatiquement.</li>
              <li>Elle peut se tromper : vérifiez avant de décider.</li>
            </ul>
          </div>
        </aside>
      </div>
    </Page>
  );
}
