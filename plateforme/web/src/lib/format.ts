// Mise en forme en français (dates, nombres, plateformes, initiales).
const MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const JOURS = ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."];

export const PLATEFORMES: Record<string, string> = { x: "X", telegram: "Telegram", bluesky: "Bluesky", tumblr: "Tumblr" };
export const nomPlateforme = (p?: string | null) => (p ? PLATEFORMES[p.toLowerCase()] ?? p : "—");

export const nombre = (n?: number | null) =>
  n === null || n === undefined || Number.isNaN(n) ? "—" : Math.round(n).toLocaleString("fr-FR");

export const deux = (n: number) => String(n).padStart(2, "0");

// Toutes les heures sont affichées à l'heure de PARIS, quel que soit le fuseau de l'ordinateur (recette du 2 déc. :
// « 18:26 » affiché alors qu'il était 16:28 à Paris).
const FUSEAU = "Europe/Paris";
const PARTIES = new Intl.DateTimeFormat("fr-FR", { timeZone: FUSEAU, year: "numeric", month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });

function paris(iso: string): { a: number; m: number; j: number; h: string; mn: string } | null {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  const p: Record<string, string> = {};
  for (const x of PARTIES.formatToParts(d)) p[x.type] = x.value;
  return { a: +p.year, m: +p.month - 1, j: +p.day, h: deux(+p.hour % 24), mn: p.minute };
}

export function date(iso?: string | null, avecAnnee = true): string {
  if (!iso) return "—";
  const d = paris(iso);
  if (!d) return iso;
  return `${d.j} ${MOIS[d.m]}${avecAnnee ? " " + d.a : ""}`;
}

export function dateHeure(iso?: string | null): string {
  if (!iso) return "—";
  const d = paris(iso);
  if (!d) return iso;
  return `${date(iso)} à ${d.h}:${d.mn}`;
}

// « Auj., 06:12 », « Hier, 18:40 », sinon « 28 nov. » (jours comptés à l'heure de Paris)
export function relatif(iso?: string | null): string {
  if (!iso) return "—";
  const d = paris(iso);
  const n = paris(new Date().toISOString());
  if (!d || !n) return iso;
  const ecart = Math.round((Date.UTC(n.a, n.m, n.j) - Date.UTC(d.a, d.m, d.j)) / 86400000);
  if (ecart === 0) return `Auj., ${d.h}:${d.mn}`;
  if (ecart === 1) return `Hier, ${d.h}:${d.mn}`;
  return date(iso, d.a !== n.a);
}

export const jourCourt = (iso: string) => {
  const d = new Date(iso + "T12:00:00");
  return `${d.getDate()} ${MOIS[d.getMonth()]}`;
};
export const jourLong = (iso: string) => {
  const d = new Date(iso + "T12:00:00");
  return `${JOURS[d.getDay()]} ${d.getDate()} ${MOIS[d.getMonth()]}`;
};

export function initiales(texte?: string | null): string {
  const t = (texte || "?").replace(/[^\p{L}\s]+/gu, " ").replace(/\s+/g, " ").trim();
  const mots = t.split(/\s+/).filter(Boolean);
  if (mots.length >= 2) return (mots[0][0] + mots[1][0]).toUpperCase();
  return (t.slice(0, 2) || "?").toUpperCase();
}

export const pluriel = (n: number, un: string, plusieurs: string) => `${nombre(n)} ${n > 1 ? plusieurs : un}`;

export const arobase = (pseudo: string, plateforme?: string | null) =>
  plateforme === "telegram" || plateforme === "tumblr" ? pseudo : `@${pseudo}`;
