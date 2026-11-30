// Mise en forme en français (dates, nombres, plateformes, initiales).
const MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const JOURS = ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."];

export const PLATEFORMES: Record<string, string> = { x: "X", telegram: "Telegram", bluesky: "Bluesky", tumblr: "Tumblr" };
export const nomPlateforme = (p?: string | null) => (p ? PLATEFORMES[p.toLowerCase()] ?? p : "—");

export const nombre = (n?: number | null) =>
  n === null || n === undefined || Number.isNaN(n) ? "—" : Math.round(n).toLocaleString("fr-FR");

export const deux = (n: number) => String(n).padStart(2, "0");

export function date(iso?: string | null, avecAnnee = true): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${d.getDate()} ${MOIS[d.getMonth()]}${avecAnnee ? " " + d.getFullYear() : ""}`;
}

export function dateHeure(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${date(iso)} à ${deux(d.getHours())}:${deux(d.getMinutes())}`;
}

// « Auj., 06:12 », « Hier, 18:40 », sinon « 28 nov. »
export function relatif(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const auj = new Date();
  const j = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const ecart = Math.round((j(auj) - j(d)) / 86400000);
  const h = `${deux(d.getHours())}:${deux(d.getMinutes())}`;
  if (ecart === 0) return `Auj., ${h}`;
  if (ecart === 1) return `Hier, ${h}`;
  return date(iso, d.getFullYear() !== auj.getFullYear());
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
