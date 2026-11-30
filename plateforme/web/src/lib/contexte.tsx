// État partagé de l'interface : profil de l'analyste et filtre de plateforme (barre du haut).
import { createContext, useContext, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, CLE_PROFIL } from "./api";
import type { Session } from "./types";

interface Ctx {
  plateforme: string;
  setPlateforme: (p: string) => void;
  profil: string | null;
  setProfil: (id: string) => void;
  session?: Session;
}

const Contexte = createContext<Ctx | null>(null);

export function FournisseurContexte({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const [plateforme, setPlateforme] = useState("toutes");
  const [profil, setProfilEtat] = useState<string | null>(() => localStorage.getItem(CLE_PROFIL));
  const { data: session } = useQuery({ queryKey: ["session", profil], queryFn: () => api.get<Session>("/api/session") });

  const setProfil = (id: string) => {
    localStorage.setItem(CLE_PROFIL, id);
    setProfilEtat(id);
    qc.invalidateQueries();
  };
  return (
    <Contexte.Provider value={{ plateforme, setPlateforme, profil, setProfil, session }}>{children}</Contexte.Provider>
  );
}

export function useCtx(): Ctx {
  const c = useContext(Contexte);
  if (!c) throw new Error("contexte absent");
  return c;
}
