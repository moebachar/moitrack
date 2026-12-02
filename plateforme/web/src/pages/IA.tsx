// IA : questions en français sur les données et synthèses prêtes. IA locale ; chaque phrase renvoie à ses sources ;
// mention constante « Suggestion de l'IA, à vérifier ». Recette du 2 déc. : attente limitée, bouton « Annuler »,
// message « IA occupée », réponses déjà calculées rendues tout de suite, le reste de l'interface reste utilisable.
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, urlMedia } from "../lib/api";
import { dateHeure } from "../lib/format";
import type { ReponseIA } from "../lib/types";
import { BandeauTitre, Bouton, Carte, Encart, IconeInfo, MentionIA, Page, Renvoi, cn } from "../components/ui";

type Etat = { disponible: boolean; occupee: boolean; delai_s: number; message: string | null };
type Exemple = { q: string; sous: string; prete: boolean };
type Synthese = { cle: string; titre: string; desc: string; prete: boolean };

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
    <article aria-label={titre ?? "Réponse de l'IA"} className="flex flex-col gap-5 border border-bord bg-surface px-4 py-6 sm:px-7">
      <div className="flex flex-wrap items-start justify-between gap-3">
        {r.titre ? <div><h2 className="m-0 text-xl leading-7 font-semibold">{r.titre}</h2>{r.sous && <div className="mt-0.5 text-sm text-discret">{r.sous}</div>}</div>
          : <span className="text-sm font-semibold text-second">Réponse</span>}
        <MentionIA />
      </div>
      {r.media && (
        <div className="h-[220px] max-w-[420px] shrink-0 overflow-hidden border border-bord bg-[#161616]">
          <video src={urlMedia(r.media)} poster={urlMedia(r.media, true)} controls preload="none" className="h-full w-full object-contain" />
        </div>
      )}
      {r.champs && r.champs.length > 0 && (
        <dl className="m-0 grid grid-cols-1 sm:grid-cols-[180px_minmax(0,1fr)] overflow-hidden border border-bord">
          {r.champs.map((c) => (
            <div key={c.nom} className="contents">
              <dt className="border-b border-bord bg-page px-4 py-3 text-[13px] font-medium text-second">{c.nom}</dt>
              <dd className="m-0 border-b border-bord px-4 py-3 text-[15px] leading-[22px]">{c.valeur}</dd>
            </div>
          ))}
        </dl>
      )}
      <ul className="m-0 flex max-w-[780px] list-disc flex-col gap-2.5 pl-5 text-base leading-[26px]">
        {phrases.map((p, i) => (
          <li key={i}><span>{p.texte}</span>{p.sources.map((n) => <Renvoi key={n} n={n} vers={lien(n)} />)}</li>
        ))}
      </ul>
      {sources.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 className="m-0 text-sm font-semibold">Sources <span className="font-medium text-discret">· {sources.length} source{sources.length > 1 ? "s" : ""}</span></h3>
          <div className="border border-bord p-1">
            {sources.map((s) => (
              <Link key={s.n} to={s.lien} className="grid grid-cols-[24px_minmax(0,1fr)] sm:grid-cols-[24px_104px_minmax(0,1fr)_auto] items-center gap-3 px-3 py-2.5 no-underline hover:bg-survol">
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
        <span>{r.deja_calculee ? "Réponse déjà calculée" : "Calculée en local"}{r.genere_le ? ` le ${dateHeure(r.genere_le)}` : ""} · à partir des données de la dernière analyse</span>
        {r.suffisant === false && <span>Les données ne suffisent pas pour répondre complètement.</span>}
      </div>
    </article>
  );
}

function Attente({ texte, onAnnuler }: { texte: string; onAnnuler: () => void }) {
  return (
    <Carte className="flex flex-col gap-3 px-6 py-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-sm text-second">{texte}</span>
        <Bouton taille="sm" onClick={onAnnuler}>Annuler</Bouton>
      </div>
      <div className="h-1 overflow-hidden rounded-full bg-grille"><div className="barre-charge h-1 w-2/5 rounded-full bg-accent" /></div>
      <span className="text-[13px] text-discret">Vous pouvez continuer à utiliser les autres pages pendant ce temps.</span>
    </Carte>
  );
}

export default function IA() {
  const [texte, setTexte] = useState("");
  const [posee, setPosee] = useState<string | null>(null);
  const [synth, setSynth] = useState<string | null>(null);
  const annul = useRef<AbortController | null>(null);
  const etat = useQuery({ queryKey: ["ia-etat"], queryFn: () => api.get<Etat>("/api/ia/etat"), refetchInterval: 15000 });
  const exemples = useQuery({ queryKey: ["ia-exemples"], queryFn: () => api.get<{ exemples: Exemple[] }>("/api/ia/exemples") });
  const liste = useQuery({ queryKey: ["ia-syntheses"], queryFn: () => api.get<{ syntheses: Synthese[] }>("/api/ia/syntheses") });
  const delai = (etat.data?.delai_s ?? 90) + 10;

  // chaque demande peut être annulée, et le navigateur abandonne de lui-même après le délai du serveur + 10 s
  const demande = (chemin: string, corps?: unknown) => {
    annul.current?.abort();
    const c = new AbortController();
    annul.current = c;
    const minuteur = setTimeout(() => c.abort(), delai * 1000);
    return api.post<ReponseIA>(chemin, corps, c.signal)
      .catch((e) => {
        if (c.signal.aborted) return { erreur: "Demande arrêtée. L'IA est peut-être occupée par la lecture des vidéos : réessayez plus tard." } as ReponseIA;
        throw e;
      })
      .finally(() => clearTimeout(minuteur));
  };
  const question = useMutation({
    mutationFn: (q: string) => demande("/api/ia/question", { question: q }),
    onSettled: () => { exemples.refetch(); etat.refetch(); },
  });
  const synthese = useMutation({
    mutationFn: ({ cle, refaire }: { cle: string; refaire?: boolean }) => demande(`/api/ia/syntheses/${cle}${refaire ? "?refaire=true" : ""}`),
    onSettled: () => { liste.refetch(); etat.refetch(); },
  });
  const annuler = () => annul.current?.abort();

  const poser = (q: string) => {
    const t = q.trim();
    if (!t) return;
    setSynth(null); setPosee(t); setTexte(""); synthese.reset();
    question.mutate(t);
  };
  const lire = (cle: string) => { setPosee(null); question.reset(); setSynth(cle); synthese.mutate({ cle }); };
  const indisponible = etat.data && !etat.data.disponible;
  const enCours = question.isPending || synthese.isPending;
  const prete = (cle: string) => liste.data?.syntheses.find((s) => s.cle === cle)?.prete;

  return (
    <>
    <BandeauTitre rubrique="ia" titre="Questions et synthèses" ariane={[{ lib: "Accueil", vers: "/" }, { lib: "IA" }]}
      sous="Posez une question en français sur les données. Chaque réponse cite ses sources."
      actions={
          <span className="inline-flex min-h-8 items-center gap-2 rounded-[16px] border border-bord bg-surface px-3 py-1 text-[13px] text-second">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></svg>
            IA locale : les données restent sur cette machine
          </span>} />
    <Page className="gap-5">
      <Encart>Les réponses et les synthèses sont des suggestions de l'IA, à vérifier avant toute décision.</Encart>
      {indisponible && (
        <div className="border border-bord bg-surface px-4 py-3 text-sm leading-[22px] text-second">
          <strong className="font-semibold text-texte">IA indisponible.</strong> {etat.data?.message} Les réponses déjà calculées restent lisibles.
        </div>
      )}
      {!indisponible && etat.data?.occupee && !enCours && (
        <div className="border border-bord bg-surface px-4 py-3 text-sm leading-[22px] text-second">
          <strong className="font-semibold text-texte">IA occupée.</strong> Une autre question est en cours de calcul. Les réponses marquées « prête » s'affichent tout de suite.
        </div>
      )}

      <div className="flex flex-wrap items-start gap-6">
        <div className="flex min-w-0 flex-[999_1_640px] flex-col gap-5">
          <Carte className="flex flex-col gap-3 px-5 py-4">
            <label htmlFor="question-ia" className="text-sm font-semibold">Votre question</label>
            <textarea id="question-ia" rows={2} value={texte} onChange={(e) => setTexte(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); if (!enCours) poser(texte); } }}
              placeholder="Par exemple : Pourquoi ce compte est-il signalé ?"
              className="champ box-border w-full resize-y px-3 py-2.5 text-[15px] leading-6 text-texte" />
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="text-[13px] text-discret">Entrée pour envoyer · une nouvelle question peut prendre jusqu'à {etat.data?.delai_s ?? 90} secondes</span>
              <Bouton variante="primaire" disabled={!texte.trim() || enCours || !!indisponible} onClick={() => poser(texte)}>Envoyer</Bouton>
            </div>
          </Carte>

          {!posee && !synth && (
            <div className="flex flex-col gap-2.5">
              <div className="text-sm font-medium text-second">Exemples de questions</div>
              <div className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(240px,1fr))]">
                {exemples.data?.exemples.map((e) => (
                  <button key={e.q} disabled={!!indisponible && !e.prete} onClick={() => poser(e.q)}
                    className="flex cursor-pointer flex-col gap-1 border border-bord bg-surface px-4 py-3.5 text-left text-texte hover:bg-page disabled:cursor-not-allowed disabled:opacity-60">
                    <span className="text-[15px] leading-[22px] font-medium">« {e.q} »</span>
                    <span className="text-[13px] text-discret">{e.sous}{e.prete ? " · réponse prête" : ""}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {posee && (
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="flex flex-col gap-1.5"><span className="text-[13px] text-discret">Votre question</span>
                <span className="text-[19px] leading-7 font-semibold">{posee}</span></div>
              <Bouton onClick={() => { annuler(); setPosee(null); question.reset(); }}>Nouvelle question</Bouton>
            </div>
          )}
          {question.isPending && <Attente texte="Recherche dans les fiches, les preuves et les opérations, puis rédaction par l'IA locale…" onAnnuler={annuler} />}
          {synthese.isPending && <Attente texte={prete(synth ?? "") ? "Ouverture de la synthèse…" : "Rédaction de la synthèse par l'IA locale…"} onAnnuler={annuler} />}
          {posee && question.data && <Document r={question.data} />}
          {posee && question.error && <Document r={{ erreur: (question.error as Error).message }} />}
          {synth && synthese.data && (
            <>
              <Document r={synthese.data} titre={synthese.data.titre} />
              {synth !== "video" && !synthese.data.erreur && (
                <div><Bouton taille="sm" disabled={enCours || !!indisponible} onClick={() => synthese.mutate({ cle: synth, refaire: true })}>Refaire cette synthèse</Bouton></div>
              )}
            </>
          )}
          {synth && synthese.error && <Document r={{ erreur: (synthese.error as Error).message }} />}
        </div>

        <aside aria-labelledby="titre-syntheses" className="flex min-w-0 flex-[1_1_320px] flex-col gap-3">
          <div>
            <h2 id="titre-syntheses" className="m-0 text-xl leading-7 font-bold">Synthèses prêtes</h2>
            <p className="m-0 mt-0.5 text-sm leading-[21px] text-second">Faites une fois par analyse, puis gardées.</p>
          </div>
          {liste.data?.syntheses.map((s) => {
            const actif = synth === s.cle;
            const liseret = { passage: "#A1559A", groupe: "#4A63A6", video: "#E0703F" }[s.cle] ?? "#1F2D8F";
            return (
              <button key={s.cle} aria-pressed={actif} disabled={enCours || (!s.prete && !!indisponible)} onClick={() => lire(s.cle)}
                style={{ borderTop: `4px solid ${liseret}` }}
                className={cn("flex cursor-pointer flex-col gap-1 border px-[18px] py-4 text-left text-texte disabled:cursor-not-allowed disabled:opacity-70",
                  actif ? "border-accent bg-accent-clair" : "border-bord bg-surface hover:bg-page")}>
                <span className="text-[15px] leading-[22px] font-semibold">{s.titre}</span>
                <span className="text-sm leading-[21px] text-second">{s.desc}</span>
                <span className="text-xs text-discret">{s.prete ? "Prête" : `À rédiger par l'IA (jusqu'à ${etat.data?.delai_s ?? 90} s)`}</span>
              </button>
            );
          })}
          <div className="mt-2 flex flex-col gap-2 border border-bord bg-surface px-[18px] py-4">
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
    </>
  );
}
