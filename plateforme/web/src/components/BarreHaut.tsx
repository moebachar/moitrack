// Barre de navigation horizontale (toutes les pages) : logo, 6 pages, recherche, filtre de plateforme, profil.
import * as Menu from "@radix-ui/react-dropdown-menu";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, lienCompte } from "../lib/api";
import { useCtx } from "../lib/contexte";
import { arobase, date, dateHeure, initiales, nombre, nomPlateforme } from "../lib/format";
import type { CompteResume } from "../lib/types";
import { Chevron, cn, Segmente } from "./ui";

export const Logo = ({ taille = 28 }: { taille?: number }) => (
  <svg width={taille} height={taille} viewBox="0 0 28 28" aria-hidden>
    <rect width="28" height="28" rx="7" fill="#155E75" />
    <path d="M7 18l5-6 4 4 5-7" fill="none" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    <circle cx="21" cy="9" r="2" fill="#FFFFFF" />
  </svg>
);

const PAGES = [
  { vers: "/", lib: "Accueil", fin: true },
  { vers: "/alertes", lib: "Alertes" },
  { vers: "/operations", lib: "Opérations" },
  { vers: "/reseau", lib: "Réseau" },
  { vers: "/preuves", lib: "Preuves" },
  { vers: "/ia", lib: "IA" },
];

function Recherche() {
  const [q, setQ] = useState("");
  const [ouvert, setOuvert] = useState(false);
  const nav = useNavigate();
  const boite = useRef<HTMLDivElement>(null);
  const { data } = useQuery({
    queryKey: ["recherche", q],
    queryFn: () => api.get<{ comptes: CompteResume[]; operations: { id: string; titre: string; date: string; extrait: string }[]; medias: { nom: string; n: number }[] }>(
      `/api/recherche?q=${encodeURIComponent(q)}`),
    enabled: q.trim().length >= 2,
  });
  useEffect(() => {
    const f = (e: MouseEvent) => { if (boite.current && !boite.current.contains(e.target as Node)) setOuvert(false); };
    document.addEventListener("mousedown", f);
    return () => document.removeEventListener("mousedown", f);
  }, []);
  const aller = (chemin: string) => { setOuvert(false); setQ(""); nav(chemin); };
  const resultats = data && (data.comptes.length + data.operations.length + data.medias.length > 0);
  return (
    <div ref={boite} className="relative">
      <label className="flex h-9 w-[220px] items-center gap-2 rounded-md border border-bord-fort bg-surface px-2.5 text-discret focus-within:border-accent focus-within:shadow-[0_0_0_3px_#E7F1F4]">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
          <circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" />
        </svg>
        <span className="sr-only">Rechercher un compte, un média imité ou une opération</span>
        <input type="search" placeholder="Rechercher…" value={q}
          onChange={(e) => { setQ(e.target.value); setOuvert(true); }}
          onFocus={() => setOuvert(true)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && data?.comptes[0]) aller(lienCompte(data.comptes[0].id));
            if (e.key === "Escape") setOuvert(false);
          }}
          className="min-w-0 flex-1 border-0 bg-transparent text-sm text-texte outline-none" />
      </label>
      {ouvert && q.trim().length >= 2 && (
        <div className="absolute top-11 right-0 z-30 w-[340px] rounded-lg border border-bord bg-surface p-1 shadow-[0_8px_24px_rgba(16,24,40,0.08)]">
          {!resultats && <div className="px-3 py-3 text-sm text-second">Aucun compte, média imité ni opération pour « {q} ».</div>}
          {data?.medias.map((m) => (
            <button key={m.nom} onClick={() => aller(`/preuves?q=${encodeURIComponent(q.trim())}`)}
              className="flex w-full cursor-pointer flex-col rounded-md border-0 bg-transparent px-3 py-2 text-left hover:bg-survol">
              <span className="truncate text-sm font-semibold text-texte">{m.nom}</span>
              <span className="text-[13px] text-discret">Média imité · {m.n} vidéo{m.n > 1 ? "s" : ""} à ses couleurs · voir les preuves</span>
            </button>
          ))}
          {data?.comptes.map((c) => (
            <button key={c.id} onClick={() => aller(lienCompte(c.id))}
              className="flex w-full cursor-pointer items-center gap-3 rounded-md border-0 bg-transparent px-3 py-2 text-left hover:bg-survol">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-texte">{arobase(c.pseudo, c.plateforme)}</span>
                <span className="block truncate text-[13px] text-discret">{c.nom || "—"} · {nomPlateforme(c.plateforme)}</span>
              </span>
              {c.alerte && <span className="text-xs font-medium text-accent">signalé</span>}
            </button>
          ))}
          {data?.operations.map((o) => (
            <button key={o.id} onClick={() => aller(`/operations/${o.id}`)}
              className="flex w-full cursor-pointer flex-col rounded-md border-0 bg-transparent px-3 py-2 text-left hover:bg-survol">
              <span className="truncate text-sm font-medium text-texte">{o.titre}</span>
              <span className="line-clamp-2 text-[13px] text-discret">Opération du {date(o.date)} · {o.extrait}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function Profil() {
  const { session, profil, setProfil } = useCtx();
  const moi = session?.equipe.find((m) => m.id === profil);
  return (
    <Menu.Root>
      <Menu.Trigger asChild>
        <button aria-label={moi ? `Mon profil : ${moi.nom}, ${moi.role}` : "Choisir mon profil"}
          className="flex h-10 cursor-pointer items-center gap-1.5 rounded-md border-0 bg-transparent px-1.5 text-second hover:bg-puce">
          <span className={cn("flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold",
            moi ? "bg-accent-clair text-accent" : "border border-dashed border-eteint text-discret")}>
            {moi ? initiales(moi.nom) : "?"}
          </span>
          <Chevron sens="bas" className="h-3.5 w-3.5" />
        </button>
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content align="end" sideOffset={6}
          className="z-50 w-64 rounded-lg border border-bord bg-surface p-1 text-texte shadow-[0_8px_24px_rgba(16,24,40,0.08)]">
          <div className="px-3 pt-2 pb-1.5 text-[13px] text-discret">{moi ? "Connecté en tant que" : "Qui êtes-vous ?"}</div>
          {session?.equipe.map((m) => (
            <Menu.Item key={m.id} onSelect={() => setProfil(m.id)}
              className={cn("flex cursor-pointer items-center gap-3 rounded-md px-3 py-2 text-sm outline-none data-[highlighted]:bg-survol",
                m.id === profil && "bg-accent-clair")}>
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-grille text-[11px] font-semibold text-second">{initiales(m.nom)}</span>
              <span className="flex-1"><span className="block font-medium">{m.nom}</span><span className="block text-xs text-discret">{m.role}</span></span>
            </Menu.Item>
          ))}
          <div className="border-t border-grille px-3 pt-2 pb-1.5 text-xs leading-5 text-discret">
            Le profil Lecteur consulte sans rien modifier.
          </div>
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  );
}

export function BandeauDonnees() {
  const { passageChange, recharger, session } = useCtx();
  if (!passageChange || !session) return null;
  return (
    <div role="status" className="flex flex-wrap items-center justify-center gap-3 border-b border-bord bg-[#FDF1DC] px-8 py-2.5 text-sm text-[#7A4B00]">
      Les données ont été mises à jour pendant votre session ({session.passage.libelle ?? "nouvelle analyse"}, {dateHeure(session.passage.exporte_le)}).
      <button onClick={recharger} className="cursor-pointer rounded-md border border-[#E8C98F] bg-white px-3 py-1 text-[13px] font-medium text-[#7A4B00]">Afficher les nouvelles données</button>
    </div>
  );
}

export function PiedDePage() {
  const { session } = useCtx();
  if (!session) return null;
  const p = session.passage;
  return (
    <footer className="mx-auto max-w-[1600px] px-8 pb-8 text-[13px] text-discret" title={`Passage : ${p.nom}`}>
      Données de l'analyse du {dateHeure(p.exporte_le)} (heure de Paris) · {nombre(p.comptes_analyses)} comptes examinés ·
      indices pour l'analyste, pas des verdicts.
    </footer>
  );
}

export function BarreHaut() {
  const { plateforme, setPlateforme, session } = useCtx();
  return (
    <header className="sticky top-0 z-20 border-b border-bord bg-surface">
      <div className="flex flex-wrap items-center gap-x-6 px-8">
        <Link to="/" aria-label="moitrack, accueil" className="flex h-16 items-center gap-2.5 text-texte no-underline hover:text-texte">
          <Logo /><span className="text-[17px] font-semibold tracking-[-0.01em]">moitrack</span>
        </Link>
        <nav aria-label="Navigation principale" className="flex flex-wrap">
          {PAGES.map((p) => (
            <NavLink key={p.vers} to={p.vers} end={p.fin}
              className={({ isActive }) => cn(
                "box-border flex h-16 items-center gap-2 border-y-2 border-t-transparent px-3.5 text-sm whitespace-nowrap no-underline",
                isActive ? "border-b-accent font-semibold !text-accent" : "border-b-transparent font-medium !text-second hover:bg-page hover:!text-texte")}>
              {({ isActive }) => (
                <>
                  {p.lib}
                  {p.vers === "/alertes" && session && (
                    <span className={cn("rounded-full px-[7px] text-xs leading-5 font-semibold tabular",
                      isActive ? "bg-accent-clair text-accent" : "bg-puce text-second")}>{session.a_traiter}</span>
                  )}
                </>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto flex flex-wrap items-center gap-3 py-3">
          <Recherche />
          <Segmente label="Plateforme" valeur={plateforme} onChange={setPlateforme}
            options={[{ val: "toutes", lib: "Toutes" }, { val: "x", lib: "X" }, { val: "telegram", lib: "Telegram" },
              { val: "bluesky", lib: "Bluesky" }, { val: "tumblr", lib: "Tumblr" }]} />
          <Profil />
        </div>
      </div>
    </header>
  );
}
