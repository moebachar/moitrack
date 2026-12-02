// État partagé de l'interface : profil de l'analyste, filtre de plateforme (barre du haut), et analyse affichée
// (avec alerte si elle change pendant la session — recette du 2 déc. : « 70 → 67 alertes sans prévenir »).
import { createContext, useContext, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, CLE_PROFIL } from "./api";
import type { Session } from "./types";

interface Ctx {
  plateforme: string;
  setPlateforme: (p: string) => void;
  profil: string | null;
  setProfil: (id: string) => void;
  session?: Session;
  lecteur: boolean;
  peutAgir: boolean;
  passageChange: boolean;
  recharger: () => void;
}

const Contexte = createContext<Ctx | null>(null);

export function FournisseurContexte({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const [plateforme, setPlateforme] = useState("toutes");
  const [profil, setProfilEtat] = useState<string | null>(() => localStorage.getItem(CLE_PROFIL));
  const premier = useRef<string | null>(null);
  const { data: session } = useQuery({
    queryKey: ["session", profil, plateforme],
    queryFn: () => api.get<Session>(`/api/session?plateforme=${plateforme}`),
    refetchInterval: 60_000,
  });
  if (session && premier.current === null) premier.current = session.passage.id;
  const passageChange = !!session && premier.current !== null && premier.current !== session.passage.id;

  const setProfil = (id: string) => {
    localStorage.setItem(CLE_PROFIL, id);
    setProfilEtat(id);
    qc.invalidateQueries();
  };
  const recharger = () => {
    premier.current = session?.passage.id ?? null;
    qc.invalidateQueries();
  };
  const lecteur = session?.moi?.role === "Lecteur";
  const peutAgir = !!session && !lecteur;   // boutons d'action : seulement une fois le profil connu
  return (
    <Contexte.Provider value={{ plateforme, setPlateforme, profil, setProfil, session, lecteur, peutAgir, passageChange, recharger }}>
      {children}
    </Contexte.Provider>
  );
}

export function useCtx(): Ctx {
  const c = useContext(Contexte);
  if (!c) throw new Error("contexte absent");
  return c;
}
