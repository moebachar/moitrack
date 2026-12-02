// Composants de base du système de design v3 (« style service public ») : primitives Radix + Tailwind.
// Coins droits, un seul bleu d'action, badges d'état en capitales (libellé + forme, jamais la couleur seule).
import * as Dialog from "@radix-ui/react-dialog";
import * as Collapsible from "@radix-ui/react-collapsible";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import { Link, type LinkProps } from "react-router-dom";
import { useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import type { Statut } from "../lib/types";
import { initiales, nomPlateforme } from "../lib/format";
import { Picto, type Rubrique } from "./Pictos";

export const cn = (...c: ClassValue[]) => twMerge(clsx(c));

// ---------------------------------------------------------------- boutons
const BTN = {
  primaire: "bg-accent text-white font-medium hover:bg-accent-fonce disabled:bg-[#E5E5E5] disabled:text-[#929292] disabled:cursor-not-allowed",
  secondaire: "bg-surface text-accent font-medium border border-accent hover:bg-survol disabled:border-bord disabled:text-eteint disabled:cursor-not-allowed",
  discret: "bg-transparent text-accent font-medium hover:bg-page",
};
const TAILLE = { md: "min-h-10 px-6 py-2 text-base", lg: "min-h-11 px-6 py-2 text-base", sm: "min-h-8 px-3 py-1 text-sm" };

type Var = keyof typeof BTN;
type Tai = keyof typeof TAILLE;

export function Bouton({ variante = "secondaire", taille = "md", className, ...p }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Var; taille?: Tai }) {
  return (
    <button {...p}
      className={cn("inline-flex cursor-pointer items-center justify-center gap-2 text-center no-underline", BTN[variante], TAILLE[taille], className)} />
  );
}

export function BoutonLien({ variante = "secondaire", taille = "md", className, ...p }:
  LinkProps & { variante?: Var; taille?: Tai }) {
  return (
    <Link {...p}
      className={cn("inline-flex items-center justify-center gap-2 text-center no-underline", BTN[variante],
        variante === "primaire" && "!text-white", variante !== "primaire" && "!text-accent", TAILLE[taille], className)} />
  );
}

export function LienTexte({ className, ...p }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button {...p}
      className={cn("cursor-pointer border-0 bg-transparent p-0 font-medium text-accent underline underline-offset-[3px] hover:text-accent-fonce", className)} />
  );
}

export const Chevron = ({ className, sens = "droite" }: { className?: string; sens?: "droite" | "bas" | "gauche" }) => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"
    strokeLinejoin="round" aria-hidden className={className}>
    {sens === "droite" && <path d="m9 18 6-6-6-6" />}
    {sens === "bas" && <path d="m6 9 6 6 6-6" />}
    {sens === "gauche" && <path d="M19 12H5M12 19l-7-7 7-7" />}
  </svg>
);

export const Fleche = ({ className }: { className?: string }) => (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#1F2D8F" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden className={className}>
    <path d="M5 12h14M13 6l6 6-6 6" />
  </svg>
);

export const IconeFermer = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#3A3A3A" strokeWidth="2" strokeLinecap="round" aria-hidden>
    <path d="M18 6 6 18M6 6l12 12" />
  </svg>
);

export const IconeInfo = ({ taille = 14, couleur = "currentColor" }: { taille?: number; couleur?: string }) => (
  <svg width={taille} height={taille} viewBox="0 0 24 24" fill="none" stroke={couleur} strokeWidth="2" strokeLinecap="round"
    strokeLinejoin="round" aria-hidden className="shrink-0">
    <circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" />
  </svg>
);

// ---------------------------------------------------------------- badges
const STATUTS: Record<Statut, { lib: string; fond: string; texte: string; forme: ReactNode }> = {
  nouveau: { lib: "Nouveau", fond: "#FEECC2", texte: "#6B5534", forme: <circle cx="6" cy="6" r="4" fill="currentColor" /> },
  en_cours: {
    lib: "En cours", fond: "#E8EDFF", texte: "#0059B8",
    forme: <><circle cx="6" cy="6" r="4.25" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M6 1.75a4.25 4.25 0 0 1 0 8.5z" fill="currentColor" /></>,
  },
  a_trancher: { lib: "À trancher", fond: "#FFE9E6", texte: "#A33A00", forme: <path d="M6 1.5 10.5 6 6 10.5 1.5 6z" fill="none" stroke="currentColor" strokeWidth="1.5" /> },
  decide: { lib: "Décidé", fond: "#B8FEC9", texte: "#136A33", forme: <path d="M2.5 6.2 5 8.5l4.5-5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /> },
};
export const libelleStatut = (s: Statut) => STATUTS[s].lib;

export function BadgeStatut({ statut }: { statut: Statut }) {
  const s = STATUTS[statut] ?? STATUTS.nouveau;
  return (
    <span className="inline-flex h-6 items-center gap-1.5 rounded-[4px] px-2 text-xs font-bold tracking-[.02em] whitespace-nowrap uppercase"
      style={{ background: s.fond, color: s.texte }}>
      <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden>{s.forme}</svg>
      {s.lib}
    </span>
  );
}

// Tags de plateforme : neutres, texte seul (ni logo, ni couleur de marque)
export function BadgePlateforme({ plateforme, petit }: { plateforme?: string | null; petit?: boolean }) {
  return (
    <span className={cn("inline-flex items-center rounded-[16px] bg-puce text-second whitespace-nowrap", petit ? "px-2.5 py-0.5 text-xs" : "px-3 py-1 text-sm")}>
      {nomPlateforme(plateforme)}
    </span>
  );
}

// Étiquette de thème (teinte de rubrique)
export function Tag({ children, fond, texte, className }: { children: ReactNode; fond: string; texte: string; className?: string }) {
  return (
    <span className={cn("inline-flex items-center self-start rounded-[16px] px-2.5 py-0.5 text-[13px] font-bold", className)} style={{ background: fond, color: texte }}>
      {children}
    </span>
  );
}

export function Pastille({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-[16px] bg-puce px-3 py-1 text-[13px] text-second", className)}>{children}</span>
  );
}

export function Etiquette({ etiquette }: { etiquette: number | null | undefined }) {
  if (etiquette === 1) return <Pastille className="bg-accent-clair font-bold text-accent">Déjà vérifié : bot de la campagne</Pastille>;
  if (etiquette === 0) return <Pastille className="font-bold">Déjà vérifié : humain</Pastille>;
  return null;
}

export function Avatar({ texte, taille = 32, accent }: { texte?: string | null; taille?: number; accent?: boolean }) {
  return (
    <span className={cn("inline-flex shrink-0 items-center justify-center rounded-full font-semibold", accent ? "bg-accent-clair text-accent" : "bg-puce text-second")}
      style={{ width: taille, height: taille, fontSize: Math.max(11, Math.round(taille * 0.36)) }} aria-hidden>
      {initiales(texte)}
    </span>
  );
}

export function MentionIA({ texte = "Suggestion de l'IA, à vérifier" }: { texte?: string }) {
  return (
    <span className="inline-flex min-h-7 items-center gap-1.5 rounded-[4px] bg-puce px-2.5 text-[13px] font-bold tracking-[.02em] text-second uppercase">
      {texte}
    </span>
  );
}

export function Renvoi({ n, vers }: { n: number; vers?: string }) {
  const cls = "ml-1 inline-flex h-5 min-w-5 items-center justify-center bg-accent-clair px-1 align-[2px] text-xs font-bold leading-none text-accent no-underline";
  return vers ? <Link to={vers} aria-label={`Source ${n}`} className={cls}>{n}</Link> : <span className={cls}>{n}</span>;
}

// Encart d'information : liseré gauche bleu sur fond bleu 975
export function Encart({ children, className, ton = "info" }: { children: ReactNode; className?: string; ton?: "info" | "neutre" | "attention" }) {
  const t = { info: "border-accent bg-survol", neutre: "border-second bg-page", attention: "border-[#A33A00] bg-[#FFE9E6]" }[ton];
  return (
    <div role="note" className={cn("flex items-start gap-2.5 border-l-4 px-4 py-2.5 text-sm leading-[22px] text-second", t, className)}>
      <span className="mt-[3px]"><IconeInfo taille={16} /></span><div className="min-w-0">{children}</div>
    </div>
  );
}

// ---------------------------------------------------------------- mise en page
export function Carte({ children, className, ...p }: { children: ReactNode; className?: string } & React.HTMLAttributes<HTMLElement>) {
  return <section {...p} className={cn("border border-bord bg-surface", className)}>{children}</section>;
}

export function EnTeteCarte({ titre, message, droite, id }: { titre: string; message?: ReactNode; droite?: ReactNode; id?: string }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h2 id={id} className="m-0 text-xl leading-7 font-bold">{titre}</h2>
        {message && <p className="m-0 mt-0.5 text-sm leading-[22px] text-second">{message}</p>}
      </div>
      {droite}
    </div>
  );
}

// Fil d'Ariane
export function FilAriane({ etapes }: { etapes: { lib: ReactNode; vers?: string }[] }) {
  return (
    <nav aria-label="Fil d'Ariane" className="text-sm leading-6 text-discret">
      {etapes.map((e, i) => (
        <span key={i}>
          {i > 0 && <span aria-hidden className="mx-2">›</span>}
          {e.vers ? <Link to={e.vers} className="!text-second underline">{e.lib}</Link> : <span aria-current="page">{e.lib}</span>}
        </span>
      ))}
    </nav>
  );
}

// Teintes des bandeaux de titre, par rubrique
export const RUBRIQUES: Record<Exclude<Rubrique, "profil">, { fond: string; bord: string; texte: string }> = {
  accueil: { fond: "#F4F5FD", bord: "#DDE0F5", texte: "#1F2D8F" },
  alertes: { fond: "#FDEFE9", bord: "#F6D3C4", texte: "#9A3F1E" },
  ia: { fond: "#FAF0F9", bord: "#EDD2EA", texte: "#7E3A76" },
  reseau: { fond: "#EDF0FC", bord: "#CFD7F2", texte: "#34497F" },
  preuves: { fond: "#E3F6F2", bord: "#BFE6DE", texte: "#006B60" },
  operations: { fond: "#FDF6E3", bord: "#F1E2B5", texte: "#6E5714" },
};

// Bandeau de titre coloré de la rubrique : fil d'Ariane, titre, phrase, actions, pictogramme
export function BandeauTitre({ rubrique, titre, sous, actions, ariane }:
  { rubrique: Exclude<Rubrique, "profil">; titre: ReactNode; sous?: ReactNode; actions?: ReactNode; ariane?: { lib: ReactNode; vers?: string }[] }) {
  const r = RUBRIQUES[rubrique];
  return (
    <section aria-labelledby="titre-page" style={{ background: r.fond, borderBottom: `1px solid ${r.bord}` }}>
      <div className="mx-auto box-border flex max-w-[1248px] items-center gap-x-12 gap-y-6 px-4 pt-6 pb-8 sm:px-6 sm:pb-9">
        <div className="flex min-w-0 flex-1 flex-col gap-3">
          {ariane && <FilAriane etapes={ariane} />}
          <h1 id="titre-page" className="m-0 text-[28px] leading-9 font-bold tracking-[-0.01em] break-words sm:text-[40px] sm:leading-[48px]">{titre}</h1>
          {sous && <p className="m-0 max-w-[720px] text-base leading-7 text-second sm:text-lg">{sous}</p>}
          {actions && <div className="mt-2 flex flex-wrap items-center gap-3">{actions}</div>}
        </div>
        <Picto rubrique={rubrique} taille={160} className="hidden md:block" />
      </div>
    </section>
  );
}

export function TitrePage({ titre, sous, droite }: { titre: ReactNode; sous?: ReactNode; droite?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="m-0 text-[28px] leading-9 font-bold sm:text-[36px] sm:leading-[44px]">{titre}</h1>
        {sous && <p className="m-0 mt-1.5 text-base leading-7 text-second">{sous}</p>}
      </div>
      {droite && <div className="flex flex-wrap gap-3">{droite}</div>}
    </div>
  );
}

export function Page({ children, className }: { children: ReactNode; large?: boolean; className?: string }) {
  return (
    <main className={cn("mx-auto box-border flex w-full max-w-[1248px] flex-col gap-6 px-4 pt-8 pb-4 sm:px-6", className)}>
      {children}
    </main>
  );
}

export function Chargement({ texte = "Chargement…" }: { texte?: string }) {
  return (
    <div className="flex flex-col gap-3 py-16 text-center text-[15px] text-second" role="status">
      {texte}
      <div className="mx-auto h-1 w-48 overflow-hidden bg-grille"><div className="barre-charge h-1 w-2/5 bg-accent" /></div>
    </div>
  );
}

export function Erreur({ erreur }: { erreur: unknown }) {
  const msg = erreur instanceof Error ? erreur.message : String(erreur);
  return (
    <div className="border border-bord bg-surface px-6 py-10 text-center text-[15px] text-second">
      Impossible de charger cette page : {msg}.<br />
      <span className="text-sm text-discret">Le serveur de la plateforme est-il démarré ? (voir plateforme/README.md)</span>
    </div>
  );
}

// Choix exclusif compact (filtres) : boutons accolés, l'actif en bleu
export function Segmente<T extends string>({ options, valeur, onChange, label }:
  { options: { val: T; lib: string }[]; valeur: T; onChange: (v: T) => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap">
      {options.map((o, i) => {
        const actif = o.val === valeur;
        return (
          <button key={o.val} aria-pressed={actif} onClick={() => onChange(o.val)}
            className={cn("min-h-9 cursor-pointer border border-accent px-3 text-sm", i > 0 && "-ml-px",
              actif ? "bg-accent font-bold text-white" : "bg-surface font-medium text-accent hover:bg-survol")}>
            {o.lib}
          </button>
        );
      })}
    </div>
  );
}

// Onglets façon service public : l'actif blanc avec liseré haut bleu, les autres sur fond bleu 950
export function Onglets<T extends string>({ onglets, actif, onChange, label }:
  { onglets: { id: T; lib: string; total?: number | string }[]; actif: T; onChange: (v: T) => void; label: string }) {
  return (
    <div role="tablist" aria-label={label} className="flex flex-wrap gap-1">
      {onglets.map((o) => {
        const a = o.id === actif;
        return (
          <button key={o.id} role="tab" aria-selected={a} onClick={() => onChange(o.id)}
            className={cn("-mb-px cursor-pointer border-0 border-t-2 px-4 py-2.5 text-base",
              a ? "border-t-accent bg-surface font-bold text-accent shadow-[inset_1px_0_0_#DDDDDD,inset_-1px_0_0_#DDDDDD]"
                : "border-t-transparent bg-accent-clair font-normal text-texte hover:bg-bleu-925")}>
            {o.lib} {o.total !== undefined && <span className="font-medium text-discret tabular">{o.total}</span>}
          </button>
        );
      })}
    </div>
  );
}

// ---------------------------------------------------------------- panneau latéral (Sheet)
export function Panneau({ ouvert, onFermer, titre, sous, largeur = 440, children, pied }:
  { ouvert: boolean; onFermer: () => void; titre: ReactNode; sous?: ReactNode; largeur?: number; children: ReactNode; pied?: ReactNode }) {
  return (
    <Dialog.Root open={ouvert} onOpenChange={(o) => !o && onFermer()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-[rgba(26,29,33,0.24)]" />
        <Dialog.Content
          className="fixed top-0 right-0 bottom-0 z-50 box-border flex max-w-full flex-col border-l border-bord bg-surface text-texte shadow-[-8px_0_24px_rgba(16,24,40,0.08)] focus:outline-none"
          style={{ width: largeur }}>
          <div className="flex items-start justify-between gap-4 border-b border-bord px-4 py-5 sm:px-6">
            <div className="min-w-0">
              <Dialog.Title className="m-0 text-[22px] leading-7 font-bold">{titre}</Dialog.Title>
              {sous ? <Dialog.Description className="m-0 text-sm text-discret">{sous}</Dialog.Description> : <Dialog.Description className="sr-only">Panneau</Dialog.Description>}
            </div>
            <Dialog.Close asChild>
              <button aria-label="Fermer" className="flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center border-0 bg-surface hover:bg-page">
                <IconeFermer />
              </button>
            </Dialog.Close>
          </div>
          <div className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto px-4 py-5 sm:px-6 [&>*]:shrink-0">{children}</div>
          {pied && <div className="flex flex-wrap justify-end gap-2 border-t border-bord px-4 py-4 sm:px-6">{pied}</div>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

// ---------------------------------------------------------------- section repliable (accordéon)
export function Repliable({ titre, resume, children, defautOuvert = false, premier = false }:
  { titre: string; resume?: ReactNode; children: ReactNode; defautOuvert?: boolean; premier?: boolean }) {
  const [ouvert, setOuvert] = useState(defautOuvert);
  return (
    <Collapsible.Root open={ouvert} onOpenChange={setOuvert} className={cn(!premier && "border-t border-bord")}>
      <Collapsible.Trigger asChild>
        <button className={cn("flex w-full cursor-pointer items-center justify-between gap-4 border-0 px-4 py-[18px] text-left text-texte sm:px-8",
          ouvert ? "bg-accent-clair" : "bg-surface hover:bg-page")}>
          <span className="min-w-0">
            <span className="text-[17px] font-bold text-accent">{titre}</span>
            {resume && <span className="ml-2.5 text-sm text-discret">{resume}</span>}
          </span>
          <span aria-hidden className="text-[22px] leading-none font-normal text-accent">{ouvert ? "−" : "+"}</span>
        </button>
      </Collapsible.Trigger>
      <Collapsible.Content className="px-4 pt-3 pb-5 sm:px-8">{children}</Collapsible.Content>
    </Collapsible.Root>
  );
}
