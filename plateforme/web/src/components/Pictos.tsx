// Pictogrammes bicolores dessinés pour moitrack (design v3) : trait bleu de 2,5 px sur un disque blanc, plus une
// seule touche de couleur. Décoratifs : masqués aux lecteurs d'écran.
import type { ReactNode } from "react";

const T = { stroke: "#1F2D8F", strokeWidth: 2.5, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, fill: "none" };

export type Rubrique = "accueil" | "alertes" | "ia" | "reseau" | "preuves" | "operations" | "profil";

const DESSINS: Record<Rubrique, ReactNode> = {
  accueil: <>
    <rect x="16" y="20" width="48" height="34" {...T} /><path d="M16 28h48" {...T} />
    <rect x="23" y="38" width="6" height="11" fill="#E0703F" /><rect x="33" y="33" width="6" height="16" fill="#E0703F" />
    <rect x="43" y="40" width="6" height="9" fill="#E0703F" /><rect x="53" y="31" width="6" height="18" fill="#1F2D8F" />
    <path d="M34 54v7M46 54v7M27 61h26" {...T} />
  </>,
  alertes: <>
    <circle cx="55" cy="25" r="8" fill="#E0703F" />
    <path d="M27 50c2-2 3-5 3-12a10 10 0 0 1 20 0c0 7 1 10 3 12z" {...T} /><path d="M22 50h36" {...T} /><path d="M36 55a4 4 0 0 0 8 0" {...T} />
  </>,
  ia: <>
    <path d="M15 20h36v24H31l-9 8v-8h-7z" {...T} /><path d="M22 28h22M22 35h13" stroke="#A1559A" strokeWidth="3.5" strokeLinecap="round" />
    <circle cx="53" cy="51" r="5" fill="#A1559A" /><circle cx="53" cy="51" r="10" {...T} /><path d="m60 58 7 7" stroke="#1F2D8F" strokeWidth="3.5" strokeLinecap="round" />
  </>,
  reseau: <>
    <path d="M23 27 40 40 58 25M40 40 29 57M40 40 55 55" {...T} />
    <circle cx="23" cy="27" r="6" fill="#4A63A6" /><circle cx="58" cy="25" r="6" fill="#4A63A6" /><circle cx="55" cy="55" r="6" fill="#4A63A6" />
    <circle cx="29" cy="57" r="5" {...T} /><circle cx="40" cy="40" r="8" fill="#1F2D8F" />
  </>,
  preuves: <>
    <rect x="12" y="22" width="25" height="19" fill="#1E9B88" opacity=".3" /><rect x="12" y="22" width="25" height="19" {...T} />
    <rect x="43" y="22" width="25" height="19" {...T} /><path d="M37 32h6" {...T} />
    <circle cx="40" cy="55" r="10" fill="#1E9B88" /><path d="m35 55 3.5 3.5 6.5-6.5" stroke="#FFFFFF" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" fill="none" />
  </>,
  operations: <>
    <circle cx="57" cy="22" r="7" fill="#D2A43A" /><path d="M15 27h17l4 5h29v25H15z" {...T} />
    <path d="M23 40h20M23 47h30" stroke="#D2A43A" strokeWidth="3.5" strokeLinecap="round" />
  </>,
  profil: <>
    <path d="M22 62c0-11 8-18 18-18s18 7 18 18z" fill="#A1559A" /><circle cx="40" cy="30" r="10" {...T} />
    <path d="M22 62c0-11 8-18 18-18s18 7 18 18" {...T} />
  </>,
};

export function Picto({ rubrique, taille = 160, fond = "#FFFFFF", className }: { rubrique: Rubrique; taille?: number; fond?: string; className?: string }) {
  return (
    <svg width={taille} height={taille} viewBox="0 0 80 80" aria-hidden className={className} style={{ flex: `0 0 ${taille}px` }}>
      <circle cx="40" cy="40" r="37" fill={fond} />
      {DESSINS[rubrique]}
    </svg>
  );
}

// Thèmes des opérations : teinte pâle, texte foncé, touche vive et pictogramme (déduits de la cible, sans rien inventer)
export interface Theme { nom: string; tint: string; ink: string; accent: string; pic: string; picA: string }
const THEMES: { motif: RegExp; theme: Theme }[] = [
  { motif: /pr[ée]sidentielle|[ée]lection|scrutin|vote|midterms|s[ée]nat|candidat/i,
    theme: { nom: "Élection", tint: "#FAF0F9", ink: "#7E3A76", accent: "#A1559A", pic: "M22 38h36v24H22z M30 38V20h20v18 M34 27h12", picA: "M30 38V20h20v18z" } },
  { motif: /sant[ée]|[ée]cole|vaccin|h[ôo]pital/i,
    theme: { nom: "Santé", tint: "#E3F6F2", ink: "#006B60", accent: "#1E9B88", pic: "M16 40 40 22l24 18 M22 36v26h36V36 M35 62V50h10v12", picA: "M38 31h4v4h4v4h-4v4h-4v-4h-4v-4h4z" } },
  { motif: /agri|paysan|ferm/i,
    theme: { nom: "Agriculture", tint: "#FDF6E3", ink: "#6E5714", accent: "#D2A43A", pic: "M40 64V22 M40 32c-6-2-9-6-9-10 M40 32c6-2 9-6 9-10 M40 42c-6-2-9-6-9-10 M40 42c6-2 9-6 9-10 M40 52c-6-2-9-6-9-10 M40 52c6-2 9-6 9-10", picA: "M18 62h44v4H18z" } },
  { motif: /sondage/i,
    theme: { nom: "Sondage", tint: "#FDEFE9", ink: "#9A3F1E", accent: "#E0703F", pic: "M22 44h8v16h-8z M36 30h8v30h-8z M50 38h8v22h-8z M18 60h44", picA: "M22 52h8v8h-8z M36 44h8v16h-8z M50 50h8v10h-8z" } },
  { motif: /sport|olymp|\bJO\b|football|coupe/i,
    theme: { nom: "Sport", tint: "#EDF0FC", ink: "#34497F", accent: "#4A63A6", pic: "M40 22a18 18 0 1 0 0.01 0z M40 31l8 6-3 9h-10l-3-9z M40 22v9 M48 37l9-3 M45 46l5 8 M35 46l-5 8 M32 37l-9-3", picA: "M40 31l8 6-3 9h-10l-3-9z" } },
  { motif: /transport|gr[èe]ve|train|m[ée]tro/i,
    theme: { nom: "Transports", tint: "#EDF0FC", ink: "#34497F", accent: "#4A63A6", pic: "M26 20h28a4 4 0 0 1 4 4v28a4 4 0 0 1-4 4H26a4 4 0 0 1-4-4V24a4 4 0 0 1 4-4z M22 42h36 M30 56l-5 8 M50 56l5 8", picA: "M27 26h11v10H27z M42 26h11v10H42z" } },
];
const DEFAUT: Theme = { nom: "Géopolitique", tint: "#F4F5FD", ink: "#1F2D8F", accent: "#E0703F",
  pic: "M40 20a20 20 0 1 0 0.01 0z M20 40h40 M40 20c-7 6-10 13-10 20s3 14 10 20 M40 20c7 6 10 13 10 20s-3 14-10 20", picA: "M33 26h14v6H33z" };
export const REPEREE: Theme = { nom: "Repérée par l'outil", tint: "#FDEFE9", ink: "#9A3F1E", accent: "#E0703F",
  pic: "M23 27 40 40 58 25M40 40 29 57M40 40 55 55", picA: "M34 34h12v12H34z" };

export const themeDe = (texte: string): Theme => THEMES.find((t) => t.motif.test(texte))?.theme ?? DEFAUT;

export function PictoTheme({ theme, taille = 96 }: { theme: Theme; taille?: number }) {
  return (
    <svg width={taille} height={taille} viewBox="0 0 80 80" aria-hidden>
      <circle cx="40" cy="40" r="34" fill="#FFFFFF" />
      <path d={theme.picA} fill={theme.accent} />
      <path d={theme.pic} {...T} />
    </svg>
  );
}

// Bandeau décoratif de la fiche compte (formes abstraites aux six teintes)
export const BandeauFiche = () => (
  <svg width="100%" height="112" viewBox="0 0 1100 112" preserveAspectRatio="xMidYMid slice" aria-hidden className="block">
    <rect width="1100" height="112" fill="#EDF0FC" /><circle cx="980" cy="20" r="70" fill="#CFD7F2" />
    <circle cx="1060" cy="96" r="38" fill="#E0703F" opacity=".85" /><path d="M820 112a60 60 0 0 1 120 0z" fill="#A1559A" opacity=".75" />
    <rect x="700" y="24" width="44" height="44" fill="#D2A43A" opacity=".8" transform="rotate(12 722 46)" />
    <circle cx="640" cy="88" r="14" fill="#1E9B88" opacity=".85" /><path d="M540 0h70l-35 40z" fill="#1F2D8F" opacity=".85" />
    <circle cx="430" cy="30" r="9" fill="#E0703F" opacity=".6" /><rect x="300" y="70" width="90" height="10" fill="#4A63A6" opacity=".35" />
  </svg>
);

export const Logo = ({ taille = 48 }: { taille?: number }) => (
  <svg width={taille} height={taille} viewBox="0 0 28 28" aria-hidden style={{ flex: `0 0 ${taille}px` }}>
    <rect width="28" height="28" fill="#1F2D8F" />
    <path d="M7 18l5-6 4 4 5-7" fill="none" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="square" />
    <circle cx="21" cy="9" r="2" fill="#FFFFFF" />
  </svg>
);
