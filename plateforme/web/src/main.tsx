import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "./index.css";
import { FournisseurContexte } from "./lib/contexte";
import { BandeauDonnees, BarreHaut, PiedDePage } from "./components/BarreHaut";
import { Page, TitrePage } from "./components/ui";
import Accueil from "./pages/Accueil";
import Alertes from "./pages/Alertes";
import Fiche from "./pages/Fiche";
import { Operation, Operations } from "./pages/Operations";
import Reseau from "./pages/Reseau";
import Preuves from "./pages/Preuves";
import IA from "./pages/IA";

const qc = new QueryClient({ defaultOptions: { queries: { staleTime: 30_000, refetchOnWindowFocus: false, retry: 1 } } });

function Introuvable() {
  return <Page><TitrePage titre="Page introuvable" sous="Utilisez la barre de navigation en haut pour revenir à une page." /></Page>;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={qc}>
      <BrowserRouter>
        <FournisseurContexte>
          <BarreHaut />
          <BandeauDonnees />
          <Routes>
            <Route path="/" element={<Accueil />} />
            <Route path="/alertes" element={<Alertes />} />
            <Route path="/comptes/*" element={<Fiche />} />
            <Route path="/operations" element={<Operations />} />
            <Route path="/operations/:id" element={<Operation />} />
            <Route path="/reseau" element={<Reseau />} />
            <Route path="/preuves" element={<Preuves />} />
            <Route path="/ia" element={<IA />} />
            <Route path="*" element={<Introuvable />} />
          </Routes>
          <PiedDePage />
        </FournisseurContexte>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
