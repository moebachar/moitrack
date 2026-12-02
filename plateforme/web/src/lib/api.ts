// Accès au serveur FastAPI (plateforme/api). Le profil choisi est envoyé dans l'en-tête X-Analyste.
export const CLE_PROFIL = "moitrack.profil";

export function profilCourant(): string | null {
  return localStorage.getItem(CLE_PROFIL);
}

export class ErreurApi extends Error {
  constructor(public statut: number, message: string) {
    super(message);
  }
}

async function appel<T>(chemin: string, init?: RequestInit): Promise<T> {
  const p = profilCourant();
  const r = await fetch(chemin, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(p ? { "X-Analyste": encodeURIComponent(p) } : {}),
      ...(init?.headers || {}),
    },
  });
  if (!r.ok) {
    let msg = `Erreur ${r.status}`;
    try {
      const j = await r.json();
      if (j?.detail) msg = typeof j.detail === "string" ? j.detail : msg;
    } catch {
      /* corps vide */
    }
    throw new ErreurApi(r.status, msg);
  }
  return r.json() as Promise<T>;
}

export const api = {
  get: <T,>(chemin: string) => appel<T>(chemin),
  post: <T,>(chemin: string, corps?: unknown, signal?: AbortSignal) =>
    appel<T>(chemin, { method: "POST", body: corps === undefined ? undefined : JSON.stringify(corps), signal }),
};

export const urlMedia = (id: string, vignette = false) =>
  `/api/media/${encodeURIComponent(id)}${vignette ? "?vignette=true" : ""}`;

// Les identifiants de comptes contiennent « : » (ex. x:123) : on les garde lisibles dans l'URL.
export const lienCompte = (id: string) => `/comptes/${id}`;
