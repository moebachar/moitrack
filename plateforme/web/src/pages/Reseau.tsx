// Réseau : le graphe seul, épuré (Sigma.js). Deux couleurs : signalé (grand point bleu pétrole, avec son nom),
// lié (petit point gris). Au clic sur un point : un petit panneau avec « Ouvrir la fiche ».
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import Graph from "graphology";
import forceAtlas2 from "graphology-layout-forceatlas2";
import Sigma from "sigma";
import { api, lienCompte } from "../lib/api";
import { useCtx } from "../lib/contexte";
import { arobase, nomPlateforme } from "../lib/format";
import type { Groupe } from "../lib/types";
import { BandeauTitre, Bouton, Carte, Chargement, Erreur, IconeFermer, Page } from "../components/ui";

interface Noeud { id: string; pseudo: string; alerte: boolean; groupe: number | null; etiquette: number | null; score: number; plateforme: string; degre: number }
interface Lien { source: string; cible: string; types: string[] }

const SIGNALE = "#1F2D8F", LIE = "#858585", ARETE = "#CECECE";

export default function Reseau() {
  const { plateforme } = useCtx();
  const [params] = useSearchParams();
  const nav = useNavigate();
  const boite = useRef<HTMLDivElement>(null);
  const cadre = useRef<HTMLDivElement>(null);
  const sigma = useRef<Sigma | null>(null);
  const [choisi, setChoisi] = useState<string | null>(params.get("compte"));
  const { data, error, isLoading } = useQuery({
    queryKey: ["reseau", plateforme],
    queryFn: () => api.get<{ noeuds: Noeud[]; liens: Lien[]; groupes: Groupe[] }>(`/api/reseau?plateforme=${plateforme}`),
  });

  const graphe = useMemo(() => {
    if (!data) return null;
    const g = new Graph({ type: "undirected", multi: false });
    data.noeuds.forEach((n, i) => {
      const a = (2 * Math.PI * i) / data.noeuds.length;
      g.addNode(n.id, {
        x: Math.cos(a) * 100, y: Math.sin(a) * 100, size: n.alerte ? 9 : 5,
        color: n.alerte ? SIGNALE : LIE, label: n.alerte ? arobase(n.pseudo, n.plateforme) : "", nom: n.pseudo, ...n,
      });
    });
    data.liens.forEach((l) => {
      if (g.hasNode(l.source) && g.hasNode(l.cible) && !g.hasEdge(l.source, l.cible))
        g.addEdge(l.source, l.cible, { size: 1.2, color: ARETE, types: l.types });
    });
    forceAtlas2.assign(g, { iterations: 400, settings: { ...forceAtlas2.inferSettings(g), gravity: 1.5, scalingRatio: 8, barnesHutOptimize: g.order > 500 } });
    return g;
  }, [data]);

  useEffect(() => {
    if (!graphe || !boite.current) return;
    const s = new Sigma(graphe, boite.current, {
      labelFont: "Public Sans Variable, Public Sans, Arial, sans-serif", labelSize: 12, labelWeight: "500", labelColor: { color: "#161616" },
      // grille de noms plus large : moins de noms qui se chevauchent (le survol et le clic montrent toujours le nom)
      labelRenderedSizeThreshold: 6, labelDensity: 0.35, labelGridCellSize: 140,
      defaultEdgeColor: ARETE, zIndex: true,
    });
    s.on("clickNode", ({ node }) => setChoisi(node));
    s.on("clickStage", () => setChoisi(null));
    s.on("enterNode", () => { if (boite.current) boite.current.style.cursor = "pointer"; });
    s.on("leaveNode", () => { if (boite.current) boite.current.style.cursor = "default"; });
    sigma.current = s;
    (window as unknown as { __sigma?: Sigma }).__sigma = s;     // pour les tests de recette dans le navigateur
    return () => { s.kill(); sigma.current = null; };
  }, [graphe]);

  // la molette fait défiler la PAGE (et non zoomer le graphe) : on l'arrête avant qu'elle n'atteigne Sigma ;
  // le zoom passe par les boutons + / −
  useEffect(() => {
    const el = cadre.current;
    if (!el) return;
    const stop = (e: WheelEvent) => e.stopPropagation();
    el.addEventListener("wheel", stop, { capture: true });
    return () => el.removeEventListener("wheel", stop, { capture: true });
  }, [data]);

  // mise en évidence du compte choisi et de ses liens
  useEffect(() => {
    const s = sigma.current;
    if (!s || !graphe) return;
    const voisins = choisi && graphe.hasNode(choisi) ? new Set(graphe.neighbors(choisi)) : null;
    s.setSetting("nodeReducer", (n, attr) => {
      if (!voisins || !choisi) return attr;
      if (n === choisi) return { ...attr, size: (attr.size as number) + 3, highlighted: true, zIndex: 2 };
      if (voisins.has(n)) return { ...attr, zIndex: 1, label: attr.nom as string };
      return { ...attr, color: "#DDDDDD", label: "" };
    });
    s.setSetting("edgeReducer", (e, attr) => {
      if (!voisins || !choisi) return attr;
      const [a, b] = graphe.extremities(e);
      return a === choisi || b === choisi ? { ...attr, color: SIGNALE, size: 2, zIndex: 1 } : { ...attr, color: "#EEEEEE" };
    });
    // NB : plus de déplacement automatique de la caméra au clic (recette du 2 déc. : il envoyait la vue hors du
    // graphe, zone blanche) ; s.refresh() redessine avec la mise en évidence
    s.refresh();
  }, [choisi, graphe]);

  const camera = (f: "plus" | "moins" | "centre") => {
    const c = sigma.current?.getCamera();
    if (!c) return;
    if (f === "plus") c.animatedZoom({ duration: 250 });
    else if (f === "moins") c.animatedUnzoom({ duration: 250 });
    else c.animatedReset({ duration: 250 });
  };

  const n = choisi && data ? data.noeuds.find((x) => x.id === choisi) : null;
  const liens = n && graphe?.hasNode(n.id) ? graphe.degree(n.id) : 0;
  const nbSignales = data?.noeuds.filter((x) => x.alerte).length ?? 0;
  return (
    <>
    <BandeauTitre rubrique="reseau" titre="Réseau" ariane={[{ lib: "Accueil", vers: "/" }, { lib: "Réseau" }]}
      sous={data ? `${nbSignales} comptes signalés et les comptes qui leur sont reliés (réponses, citations, même publication poussée). Cliquez sur un point ; zoom avec les boutons + et −.` : " "} />
    <Page>
      {isLoading && <Chargement texte="Calcul de la disposition du graphe…" />}
      {error && <Erreur erreur={error} />}
      {data && (
        <Carte className="overflow-hidden" aria-label="Graphe des comptes liés">
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-bord px-4 py-3.5 text-[13px] text-second sm:px-5">
            <span className="flex items-center gap-2"><span className="h-3.5 w-3.5 rounded-full bg-accent" />Compte signalé</span>
            <span className="flex items-center gap-2"><span className="h-[9px] w-[9px] rounded-full" style={{ background: LIE }} />Compte lié</span>
            <span className="flex items-center gap-2"><span className="w-5 border-t-[1.5px]" style={{ borderColor: ARETE }} />Répond, cite ou pousse la même publication</span>
          </div>
          <div ref={cadre} className="relative h-[460px] sm:h-[640px]">
            <div ref={boite} className="absolute inset-0" />
            <div role="group" aria-label="Zoom" className="absolute bottom-4 left-4 flex flex-col overflow-hidden border border-bord bg-surface shadow-[0_1px_2px_rgba(16,24,40,0.06)]">
              <button aria-label="Zoomer" onClick={() => camera("plus")} className="flex h-9 w-9 cursor-pointer items-center justify-center border-0 border-b border-bord bg-surface text-lg text-second hover:bg-puce">+</button>
              <button aria-label="Dézoomer" onClick={() => camera("moins")} className="flex h-9 w-9 cursor-pointer items-center justify-center border-0 border-b border-bord bg-surface text-lg text-second hover:bg-puce">−</button>
              <button aria-label="Recentrer le graphe" title="Recentrer" onClick={() => camera("centre")} className="flex h-9 w-9 cursor-pointer items-center justify-center border-0 bg-surface text-second hover:bg-puce">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" /></svg>
              </button>
            </div>
            {n && (
              <div role="region" aria-label="Compte sélectionné"
                className="absolute top-4 right-4 box-border flex w-[280px] max-w-[calc(100%-32px)] flex-col gap-3 border border-bord bg-surface px-[18px] py-4 shadow-[0_8px_24px_rgba(16,24,40,0.08)]">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="truncate text-[15px] font-semibold">{arobase(n.pseudo, n.plateforme)}</div>
                    <div className="mt-0.5 text-[13px] text-second">
                      {nomPlateforme(n.plateforme)} · {n.alerte ? "signalé" : "lié, non signalé"} · {liens} lien{liens > 1 ? "s" : ""}
                      {n.groupe !== null ? ` · groupe suspect ${n.groupe + 1}` : ""}
                      {n.etiquette === 1 ? " · bot confirmé" : n.etiquette === 0 ? " · humain vérifié" : ""}
                    </div>
                  </div>
                  <button aria-label="Fermer" onClick={() => setChoisi(null)} className="flex h-7 w-7 shrink-0 cursor-pointer items-center justify-center border-0 bg-surface hover:bg-puce"><IconeFermer /></button>
                </div>
                <Bouton variante="primaire" onClick={() => nav(lienCompte(n.id))}>Ouvrir la fiche</Bouton>
              </div>
            )}
          </div>
        </Carte>
      )}
    </Page>
    </>
  );
}
