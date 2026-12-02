// Composants de base du système de design (façon shadcn/ui : primitives Radix + Tailwind).
import * as Dialog from "@radix-ui/react-dialog";
import * as Collapsible from "@radix-ui/react-collapsible";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import { Link, type LinkProps } from "react-router-dom";
import { useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import type { Statut } from "../lib/types";
import { initiales, nomPlateforme } from "../lib/format";

export const cn = (...c: ClassValue[]) => twMerge(clsx(c));

// ---------------------------------------------------------------- boutons
const BTN = {
  primaire: "bg-accent text-white font-semibold hover:bg-accent-fonce disabled:bg-[#A9C2CB] disabled:cursor-not-allowed",
  secondaire: "bg-surface text-texte font-medium border border-bord-fort hover:bg-puce",
  discret: "bg-transparent text-second font-medium hover:bg-puce",
};
const TAILLE = { md: "h-10 px-4 text-sm", lg: "h-11 px-5 text-[15px]", sm: "h-8 px-3 text-[13px]" };

type Var = keyof typeof BTN;
type Tai = keyof typeof TAILLE;

export function Bouton({ variante = "secondaire", taille = "md", className, ...p }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Var; taille?: Tai }) {
  return (
    <button
      {...p}
      className={cn("inline-flex items-center justify-center gap-2 rounded-md cursor-pointer whitespace-nowrap no-underline",
        BTN[variante], TAILLE[taille], className)}
    />
  );
}

export function BoutonLien({ variante = "secondaire", taille = "md", className, ...p }:
  LinkProps & { variante?: Var; taille?: Tai }) {
  return (
    <Link
      {...p}
      className={cn("inline-flex items-center justify-center gap-2 rounded-md whitespace-nowrap no-underline",
        BTN[variante], variante === "primaire" && "!text-white", variante === "secondaire" && "!text-texte",
        TAILLE[taille], className)}
    />
  );
}

export function LienTexte({ className, ...p }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button {...p}
      className={cn("border-0 bg-transparent p-0 font-medium text-accent underline underline-offset-2 cursor-pointer hover:text-accent-fonce", className)} />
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

export const IconeFermer = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4F5761" strokeWidth="2" strokeLinecap="round" aria-hidden>
    <path d="M18 6 6 18M6 6l12 12" />
  </svg>
);

export const IconeInfo = ({ taille = 14 }: { taille?: number }) => (
  <svg width={taille} height={taille} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"
    strokeLinejoin="round" aria-hidden className="shrink-0">
    <circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" />
  </svg>
);

// ---------------------------------------------------------------- badges
const STATUTS: Record<Statut, { lib: string; fond: string; texte: string; forme: ReactNode }> = {
  nouveau: { lib: "Nouveau", fond: "#E8F0FB", texte: "#1D4F91", forme: <circle cx="6" cy="6" r="4" fill="currentColor" /> },
  en_cours: {
    lib: "En cours", fond: "#FDF1DC", texte: "#7A4B00",
    forme: <><circle cx="6" cy="6" r="4.25" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M6 1.75a4.25 4.25 0 0 1 0 8.5z" fill="currentColor" /></>,
  },
  a_trancher: { lib: "À trancher", fond: "#F1EBFA", texte: "#5B3A8C", forme: <path d="M6 1.5 10.5 6 6 10.5 1.5 6z" fill="none" stroke="currentColor" strokeWidth="1.5" /> },
  decide: { lib: "Décidé", fond: "#E5F3EA", texte: "#1F6B3B", forme: <path d="M2.5 6.2 5 8.5l4.5-5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /> },
};
export const libelleStatut = (s: Statut) => STATUTS[s].lib;

export function BadgeStatut({ statut }: { statut: Statut }) {
  const s = STATUTS[statut] ?? STATUTS.nouveau;
  return (
    <span className="inline-flex h-6 items-center gap-1.5 rounded-full px-2.5 text-[13px] font-medium whitespace-nowrap"
      style={{ background: s.fond, color: s.texte }}>
      <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden>{s.forme}</svg>
      {s.lib}
    </span>
  );
}

export function BadgePlateforme({ plateforme, petit }: { plateforme?: string | null; petit?: boolean }) {
  return (
    <span className={cn("inline-flex items-center rounded-full border border-bord bg-surface font-medium text-second whitespace-nowrap",
      petit ? "h-[22px] px-2 text-xs" : "h-6 px-2.5 text-[13px]")}>
      {nomPlateforme(plateforme)}
    </span>
  );
}

export function Pastille({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex h-6 items-center gap-1.5 rounded-full border border-bord bg-surface px-2.5 text-[13px] text-second", className)}>
      {children}
    </span>
  );
}

export function Etiquette({ etiquette }: { etiquette: number | null | undefined }) {
  if (etiquette === 1) return <Pastille className="border-transparent bg-accent-clair text-accent font-medium">Déjà vérifié : bot de la campagne</Pastille>;
  if (etiquette === 0) return <Pastille className="font-medium">Déjà vérifié : humain</Pastille>;
  return null;
}

export function Avatar({ texte, taille = 32, accent }: { texte?: string | null; taille?: number; accent?: boolean }) {
  return (
    <span
      className={cn("inline-flex shrink-0 items-center justify-center rounded-full font-semibold",
        accent ? "bg-accent-clair text-accent" : "bg-grille text-second")}
      style={{ width: taille, height: taille, fontSize: Math.max(11, Math.round(taille * 0.36)) }}
      aria-hidden
    >
      {initiales(texte)}
    </span>
  );
}

export function MentionIA({ texte = "Suggestion de l'IA, à vérifier" }: { texte?: string }) {
  return (
    <span className="inline-flex h-[26px] items-center gap-1.5 rounded-full bg-note px-2.5 text-xs font-medium text-second whitespace-nowrap">
      <IconeInfo taille={13} />{texte}
    </span>
  );
}

export function Renvoi({ n, vers }: { n: number; vers?: string }) {
  const cls = "ml-[3px] inline-flex h-[18px] min-w-[18px] items-center justify-center rounded bg-accent-clair px-1 align-[2px] text-[11px] font-semibold leading-none text-accent no-underline";
  return vers ? <Link to={vers} aria-label={`Source ${n}`} className={cls}>{n}</Link> : <span className={cls}>{n}</span>;
}

// ---------------------------------------------------------------- mise en page
export function Carte({ children, className, ...p }: { children: ReactNode; className?: string } & React.HTMLAttributes<HTMLElement>) {
  return <section {...p} className={cn("rounded-lg border border-bord bg-surface", className)}>{children}</section>;
}

export function EnTeteCarte({ titre, message, droite, id }: { titre: string; message?: ReactNode; droite?: ReactNode; id?: string }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 id={id} className="m-0 text-base leading-6 font-semibold">{titre}</h2>
        {message && <p className="m-0 mt-0.5 text-sm leading-[22px] text-second">{message}</p>}
      </div>
      {droite}
    </div>
  );
}

export function TitrePage({ titre, sous, droite }: { titre: ReactNode; sous?: ReactNode; droite?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="m-0 text-[26px] leading-[34px] font-semibold tracking-[-0.01em]">{titre}</h1>
        {sous && <p className="m-0 mt-1.5 text-[15px] leading-6 text-second">{sous}</p>}
      </div>
      {droite && <div className="flex flex-wrap gap-2">{droite}</div>}
    </div>
  );
}

export function Page({ children, large = true, className }: { children: ReactNode; large?: boolean; className?: string }) {
  return (
    <main className={cn("mx-auto box-border flex w-full flex-col gap-6 px-8 pt-8 pb-16", large ? "max-w-[1600px]" : "max-w-[1184px]", className)}>
      {children}
    </main>
  );
}

export function Chargement({ texte = "Chargement…" }: { texte?: string }) {
  return (
    <div className="flex flex-col gap-3 py-16 text-center text-[15px] text-second" role="status">
      {texte}
      <div className="mx-auto h-1 w-48 overflow-hidden rounded-full bg-grille"><div className="barre-charge h-1 w-2/5 rounded-full bg-accent" /></div>
    </div>
  );
}

export function Erreur({ erreur }: { erreur: unknown }) {
  const msg = erreur instanceof Error ? erreur.message : String(erreur);
  return (
    <div className="rounded-lg border border-bord bg-surface px-6 py-10 text-center text-[15px] text-second">
      Impossible de charger cette page : {msg}.<br />
      <span className="text-sm text-discret">Le serveur de la plateforme est-il démarré ? (voir plateforme/README.md)</span>
    </div>
  );
}

export function Segmente<T extends string>({ options, valeur, onChange, label }:
  { options: { val: T; lib: string }[]; valeur: T; onChange: (v: T) => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="flex gap-0.5 rounded-lg bg-puce p-[3px]">
      {options.map((o) => {
        const actif = o.val === valeur;
        return (
          <button key={o.val} aria-pressed={actif} onClick={() => onChange(o.val)}
            className={cn("h-7 cursor-pointer rounded-md border-0 px-2.5 text-[13px]",
              actif ? "bg-surface font-semibold text-texte shadow-[0_1px_2px_rgba(16,24,40,0.06)]" : "bg-transparent font-medium text-second hover:text-texte")}>
            {o.lib}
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
          <div className="flex items-start justify-between gap-4 border-b border-bord px-6 py-5">
            <div className="min-w-0">
              <Dialog.Title className="m-0 text-lg leading-[26px] font-semibold">{titre}</Dialog.Title>
              {sous ? <Dialog.Description className="m-0 text-sm text-discret">{sous}</Dialog.Description> : <Dialog.Description className="sr-only">Panneau</Dialog.Description>}
            </div>
            <Dialog.Close asChild>
              <button aria-label="Fermer" className="flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-md border-0 bg-surface hover:bg-puce">
                <IconeFermer />
              </button>
            </Dialog.Close>
          </div>
          <div className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto px-6 py-5 [&>*]:shrink-0">{children}</div>
          {pied && <div className="flex justify-end gap-2 border-t border-bord px-6 py-4">{pied}</div>}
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
        <button className="flex w-full cursor-pointer items-center justify-between gap-4 border-0 bg-surface px-8 py-[18px] text-left text-texte hover:bg-page">
          <span>
            <span className="text-base font-semibold">{titre}</span>
            {resume && <span className="ml-2.5 text-sm text-discret">{resume}</span>}
          </span>
          <Chevron sens="bas" className={cn("text-second transition-transform", ouvert && "rotate-180")} />
        </button>
      </Collapsible.Trigger>
      <Collapsible.Content className="px-8 pb-5">{children}</Collapsible.Content>
    </Collapsible.Root>
  );
}
