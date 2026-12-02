// En-tête en deux niveaux (design v3, « style service public ») : logo et accroche, liens rapides (profil), recherche ;
// puis menu principal et filtre de plateforme. Sous 1024 px, le menu se replie derrière un bouton « Menu ».
// Aussi : bandeau d'information (analyse affichée, mise à jour pendant la session) et pied de page.
import * as Menu from "@radix-ui/react-dropdown-menu";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, lienCompte } from "../lib/api";
import { useCtx } from "../lib/contexte";
import { arobase, date, dateHeure, nombre, nomPlateforme } from "../lib/format";
import type { CompteResume } from "../lib/types";
import { Logo } from "./Pictos";
import { cn, IconeFermer, IconeInfo } from "./ui";

const PAGES = [
  { vers: "/", lib: "Accueil", fin: true },
  { vers: "/alertes", lib: "Alertes" },
  { vers: "/operations", lib: "Opérations" },
  { vers: "/reseau", lib: "Réseau" },
  { vers: "/preuves", lib: "Preuves" },
  { vers: "/ia", lib: "IA" },
];

function Recherche({ id }: { id: string }) {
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
  const ligne = "flex w-full cursor-pointer flex-col border-0 bg-transparent px-3 py-2 text-left hover:bg-survol";
  return (
    <div ref={boite} role="search" className="relative w-full sm:w-auto">
      <div className="flex">
        <label htmlFor={id} className="sr-only">Rechercher un compte, un média imité ou une opération</label>
        <input id={id} type="search" placeholder="Rechercher un compte, une opération…" value={q}
          onChange={(e) => { setQ(e.target.value); setOuvert(true); }}
          onFocus={() => setOuvert(true)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && data?.comptes[0]) aller(lienCompte(data.comptes[0].id));
            if (e.key === "Escape") setOuvert(false);
          }}
          className="champ h-10 min-w-0 flex-1 rounded-[4px_0_0_0] px-4 text-[15px] text-texte shadow-[inset_0_-2px_0_#1F2D8F] sm:w-[320px] sm:flex-none" />
        <button aria-label="Rechercher" onClick={() => data?.comptes[0] && aller(lienCompte(data.comptes[0].id))}
          className="flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-[0_4px_0_0] border-0 bg-accent hover:bg-accent-fonce">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" strokeWidth="2.2" strokeLinecap="round" aria-hidden>
            <circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" />
          </svg>
        </button>
      </div>
      {ouvert && q.trim().length >= 2 && (
        <div className="absolute top-11 right-0 left-0 z-30 border border-bord bg-surface p-1 shadow-[0_8px_24px_rgba(16,24,40,0.08)] sm:left-auto sm:w-[360px]">
          {!resultats && <div className="px-3 py-3 text-sm text-second">Aucun compte, média imité ni opération pour « {q} ».</div>}
          {data?.medias.map((m) => (
            <button key={m.nom} onClick={() => aller(`/preuves?q=${encodeURIComponent(q.trim())}`)} className={ligne}>
              <span className="truncate text-sm font-bold text-texte">{m.nom}</span>
              <span className="text-[13px] text-discret">Média imité · {m.n} vidéo{m.n > 1 ? "s" : ""} à ses couleurs · voir les preuves</span>
            </button>
          ))}
          {data?.comptes.map((c) => (
            <button key={c.id} onClick={() => aller(lienCompte(c.id))} className={cn(ligne, "flex-row items-center gap-3")}>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-bold text-texte">{arobase(c.pseudo, c.plateforme)}</span>
                <span className="block truncate text-[13px] text-discret">{c.nom || "—"} · {nomPlateforme(c.plateforme)}</span>
              </span>
              {c.alerte && <span className="text-xs font-bold text-accent uppercase">signalé</span>}
            </button>
          ))}
          {data?.operations.map((o) => (
            <button key={o.id} onClick={() => aller(`/operations/${o.id}`)} className={ligne}>
              <span className="truncate text-sm font-bold text-texte">{o.titre}</span>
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
  const moi = session?.moi ?? null;   // le profil appliqué par le serveur (Lecteur pour un visiteur du lien public)
  return (
    <Menu.Root>
      <Menu.Trigger asChild>
        <button aria-label={moi ? `Mon profil : ${moi.nom}, ${moi.role}. Changer de profil` : "Choisir mon profil"}
          className="inline-flex cursor-pointer items-center gap-1.5 border-0 bg-transparent px-2.5 py-1 text-sm font-medium text-accent hover:bg-page">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
            <circle cx="12" cy="8" r="4" /><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" />
          </svg>
          {moi ? `${moi.nom} · ${moi.role}` : "Choisir mon profil"}
        </button>
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content align="end" sideOffset={6}
          className="z-50 w-64 border border-bord bg-surface p-1 text-texte shadow-[0_8px_24px_rgba(16,24,40,0.08)]">
          <div className="px-3 pt-2 pb-1.5 text-[13px] text-discret">{moi ? "Connecté en tant que" : "Qui êtes-vous ?"}</div>
          {session?.equipe.map((m) => (
            <Menu.Item key={m.id} onSelect={() => setProfil(m.id)}
              className={cn("flex cursor-pointer items-center gap-3 px-3 py-2 text-sm outline-none data-[highlighted]:bg-survol", m.id === profil && "bg-accent-clair")}>
              <span className="flex-1"><span className="block font-bold">{m.nom}</span><span className="block text-xs text-discret">{m.role}</span></span>
            </Menu.Item>
          ))}
          <div className="border-t border-grille px-3 pt-2 pb-1.5 text-xs leading-5 text-discret">Le profil Lecteur consulte sans rien modifier.</div>
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  );
}

function SelectPlateforme({ id }: { id: string }) {
  const { plateforme, setPlateforme } = useCtx();
  return (
    <label htmlFor={id} className="flex items-center gap-2.5 py-2 text-[15px] text-second">
      Plateforme
      <select id={id} value={plateforme} onChange={(e) => setPlateforme(e.target.value)}
        className="champ h-10 cursor-pointer px-3 text-[15px] text-texte">
        <option value="toutes">Toutes</option><option value="x">X</option><option value="telegram">Telegram</option>
        <option value="bluesky">Bluesky</option><option value="tumblr">Tumblr</option>
      </select>
    </label>
  );
}

function LiensMenu({ onClic, vertical }: { onClic?: () => void; vertical?: boolean }) {
  const { session } = useCtx();
  return (
    <>
      {PAGES.map((p) => (
        <NavLink key={p.vers} to={p.vers} end={p.fin} onClick={onClic}
          className={({ isActive }) => cn("flex items-center gap-2 p-4 text-base no-underline hover:bg-page",
            vertical && "border-b border-bord",
            isActive ? "font-bold !text-accent shadow-[inset_0_-2px_0_#1F2D8F]" : "font-medium !text-texte",
            isActive && vertical && "shadow-[inset_2px_0_0_#1F2D8F]")}>
          {p.lib}
          {p.vers === "/alertes" && session && (
            <span className="rounded-[4px] bg-puce px-[7px] text-xs leading-5 font-bold text-second tabular" aria-label={`${session.a_traiter} à traiter`}>{session.a_traiter}</span>
          )}
        </NavLink>
      ))}
    </>
  );
}

export function BarreHaut() {
  const [menu, setMenu] = useState(false);
  const loc = useLocation();
  useEffect(() => setMenu(false), [loc.pathname]);
  return (
    <header className="relative z-20 bg-surface shadow-[0_1px_0_#DDDDDD,0_6px_14px_rgba(0,0,18,0.06)]">
      <div className="mx-auto flex max-w-[1248px] flex-wrap items-center gap-x-8 gap-y-4 px-4 py-4 sm:px-6">
        <Link to="/" aria-label="moitrack, retour à l'accueil" className="flex min-w-0 items-center gap-3 !text-texte no-underline sm:gap-4">
          <Logo />
          <span className="flex min-w-0 flex-col">
            <span className="text-[22px] leading-7 font-bold tracking-[-0.01em]">moitrack</span>
            <span className="hidden text-sm leading-[22px] text-second sm:block">Repérer les campagnes de désinformation documentées</span>
          </span>
        </Link>
        <button aria-expanded={menu} aria-controls="menu-mobile" onClick={() => setMenu(true)}
          className="ml-auto inline-flex cursor-pointer items-center gap-2 border-0 bg-transparent px-2 py-2 text-base font-medium text-accent lg:hidden">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><path d="M4 7h16M4 12h16M4 17h16" /></svg>
          Menu
        </button>
        <div className="hidden w-full flex-col items-stretch gap-2.5 sm:w-auto lg:ml-auto lg:flex lg:items-end">
          <div className="flex flex-wrap justify-end gap-1"><Profil /></div>
          <Recherche id="recherche-globale" />
        </div>
        {/* recherche toujours visible sur petit écran */}
        <div className="w-full lg:hidden"><Recherche id="recherche-mobile" /></div>
      </div>
      <div className="hidden border-t border-bord lg:block">
        <div className="mx-auto flex max-w-[1248px] flex-wrap items-center gap-x-6 gap-y-2 pr-6 pl-2">
          <nav aria-label="Menu principal" className="flex flex-wrap"><LiensMenu /></nav>
          <div className="ml-auto"><SelectPlateforme id="filtre-plateforme" /></div>
        </div>
      </div>
      {menu && (
        <div id="menu-mobile" role="dialog" aria-modal="true" aria-label="Menu" className="fixed inset-0 z-50 overflow-y-auto bg-surface lg:hidden">
          <div className="flex justify-end px-4 py-4">
            <button onClick={() => setMenu(false)} className="inline-flex cursor-pointer items-center gap-2 border-0 bg-transparent px-2 py-2 text-base font-medium text-accent">
              Fermer <IconeFermer />
            </button>
          </div>
          <nav aria-label="Menu principal" className="flex flex-col border-t border-bord"><LiensMenu vertical onClic={() => setMenu(false)} /></nav>
          <div className="flex flex-col gap-4 px-4 py-5">
            <SelectPlateforme id="filtre-plateforme-mobile" />
            <div><Profil /></div>
          </div>
        </div>
      )}
    </header>
  );
}

// Bandeau d'information sous l'en-tête : l'analyse affichée ; alerte si elle change pendant la session
export function BandeauDonnees() {
  const { passageChange, recharger, session } = useCtx();
  if (!session) return null;
  const p = session.passage;
  if (passageChange) {
    return (
      <div role="status" className="bg-[#FFE9E6]">
        <div className="mx-auto flex max-w-[1248px] flex-wrap items-center gap-3 px-4 py-2.5 text-[15px] leading-6 text-texte sm:px-6">
          <IconeInfo taille={18} couleur="#A33A00" />
          <span><strong className="font-bold">Données mises à jour</strong> pendant votre session : nouvelle analyse du {dateHeure(p.exporte_le)}.</span>
          <button onClick={recharger} className="cursor-pointer border border-accent bg-white px-3 py-1 text-sm font-medium text-accent hover:bg-survol">Afficher les nouvelles données</button>
        </div>
      </div>
    );
  }
  return (
    <div role="note" className="bg-accent-clair" title={`Passage : ${p.nom}`}>
      <div className="mx-auto flex max-w-[1248px] items-start gap-2.5 px-4 py-2.5 text-[15px] leading-6 text-texte sm:items-center sm:px-6">
        <span className="mt-[3px] sm:mt-0"><IconeInfo taille={18} couleur="#1F2D8F" /></span>
        <span><strong className="font-bold">Données de l'analyse du {dateHeure(p.exporte_le)}</strong> (heure de Paris) · {nombre(p.comptes_analyses)} comptes examinés.
          Ce sont des indices pour l'analyste, pas des verdicts.</span>
      </div>
    </div>
  );
}

export function PiedDePage() {
  return (
    <footer className="mt-16 border-t-2 border-accent bg-surface">
      <div className="mx-auto flex max-w-[1248px] flex-wrap items-start gap-x-12 gap-y-6 px-4 py-8 sm:px-6">
        <div className="flex items-center gap-4"><Logo /><span className="text-xl font-bold">moitrack</span></div>
        <p className="m-0 min-w-0 flex-[1_1_420px] text-sm leading-6 text-second">
          moitrack aide une équipe d'analystes à repérer, sur X, Telegram, Bluesky et Tumblr, les comptes d'une campagne de
          désinformation déjà documentée. L'outil propose des indices, chacun avec sa preuve et sa source ; les analystes décident.
        </p>
      </div>
      <div className="border-t border-bord">
        <div className="mx-auto flex max-w-[1248px] flex-wrap gap-x-4 gap-y-2 px-4 py-3 text-xs leading-5 text-discret sm:px-6">
          <span>Accessibilité : non évaluée</span>
          <span>Données personnelles : traitées en local, jamais transmises</span>
          <span className="sm:ml-auto">Prototype · données réelles collectées pour la recherche</span>
        </div>
      </div>
    </footer>
  );
}
