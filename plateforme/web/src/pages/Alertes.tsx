// Alertes : liste de travail (façon ClickUp / Wrike), 6 colonnes, onglets À traiter · À moi · Toutes.
import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { createColumnHelper, flexRender, getCoreRowModel, getPaginationRowModel, getSortedRowModel, useReactTable,
  type SortingState } from "@tanstack/react-table";
import { api, lienCompte } from "../lib/api";
import { useCtx } from "../lib/contexte";
import { arobase, nomPlateforme, relatif } from "../lib/format";
import type { LigneAlerte, Statut } from "../lib/types";
import { Avatar, BadgePlateforme, BadgeStatut, Bouton, Carte, Chargement, Chevron, Erreur, Page, Segmente, TitrePage, cn, libelleStatut } from "../components/ui";

type Onglet = "traiter" | "moi" | "toutes";
const ONGLETS: { id: Onglet; lib: string }[] = [{ id: "traiter", lib: "À traiter" }, { id: "moi", lib: "À moi" }, { id: "toutes", lib: "Toutes" }];
const COLONNES = "grid-cols-[2.2fr_1fr_3.4fr_1.2fr_1.3fr_0.9fr]";
const h = createColumnHelper<LigneAlerte>();
const ORDRE_STATUT: Record<Statut, number> = { a_trancher: 0, nouveau: 1, en_cours: 2, decide: 3 };

export default function Alertes() {
  const { plateforme, profil, peutAgir } = useCtx();
  const [params, setParams] = useSearchParams();
  const onglet = (params.get("onglet") as Onglet) || "traiter";
  const [statut, setStatut] = useState<"tous" | Statut>("tous");
  const [tri, setTriEtat] = useState<SortingState>(() => JSON.parse(sessionStorage.getItem("moitrack.tri") || "[]"));
  const setTri = (t: SortingState | ((x: SortingState) => SortingState)) => setTriEtat((avant) => {
    const apres = typeof t === "function" ? t(avant) : t;
    sessionStorage.setItem("moitrack.tri", JSON.stringify(apres));
    return apres;
  });
  const nav = useNavigate();
  const { data, error, isLoading } = useQuery({
    queryKey: ["alertes", onglet, plateforme, profil],
    queryFn: () => api.get<{ lignes: LigneAlerte[]; totaux: Record<Onglet, number> }>(`/api/alertes?onglet=${onglet}&plateforme=${plateforme}`),
  });
  const lignes = useMemo(() => (data?.lignes ?? []).filter((l) => statut === "tous" || l.statut === statut), [data, statut]);

  const colonnes = useMemo(() => [
    h.accessor("pseudo", { header: "Compte" }),
    h.accessor("plateforme", { header: "Plateforme" }),
    h.accessor("raison", { header: "Raison principale", enableSorting: false }),
    h.accessor("statut", { header: "Statut", sortingFn: (a, b) => ORDRE_STATUT[a.original.statut] - ORDRE_STATUT[b.original.statut] }),
    h.accessor((l) => l.assigne_nom ?? "", { id: "assigne", header: "Assigné à" }),
    h.accessor((l) => l.derniere_publication ?? "", { id: "date", header: "Dernière publication", sortDescFirst: true }),
  ], []);
  const table = useReactTable({
    data: lignes, columns: colonnes, state: { sorting: tri }, onSortingChange: setTri,
    getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(), getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize: 25 } },
  });

  const ouvrirProchaine = async () => {
    const r = await api.get<{ id: string | null }>("/api/alertes/prochaine");
    if (r.id) nav(lienCompte(r.id));
  };
  const total = data?.totaux[onglet] ?? 0;
  const page = table.getState().pagination;

  return (
    <Page>
      <TitrePage titre="Alertes"
        sous={data ? <>{data.totaux.toutes} comptes signalés au dernier passage. Ouvrez une ligne pour voir pourquoi le compte est signalé.</> : " "}
        droite={peutAgir && <Bouton variante="primaire" taille="lg" onClick={ouvrirProchaine}>Ouvrir ma prochaine alerte<Chevron /></Bouton>} />
      <Carte>
        <div className="flex flex-wrap items-end justify-between gap-3 border-b border-bord px-5">
          <div role="tablist" aria-label="Filtrer les alertes" className="flex gap-6">
            {ONGLETS.map((o) => {
              const actif = o.id === onglet;
              return (
                <button key={o.id} role="tab" aria-selected={actif} onClick={() => setParams({ onglet: o.id })}
                  className={cn("-mb-px cursor-pointer border-0 border-b-2 bg-transparent pt-4 pb-3 text-sm",
                    actif ? "border-accent font-semibold text-accent" : "border-transparent font-medium text-second hover:text-texte")}>
                  {o.lib} <span className="font-medium text-discret tabular">{data?.totaux[o.id] ?? ""}</span>
                </button>
              );
            })}
          </div>
          <div className="py-2.5">
            <Segmente label="Statut" valeur={statut} onChange={setStatut}
              options={[{ val: "tous", lib: "Tous les statuts" }, ...(["nouveau", "en_cours", "a_trancher", "decide"] as Statut[]).map((s) => ({ val: s, lib: libelleStatut(s) }))]} />
          </div>
        </div>
        {onglet === "moi" && !profil && (
          <div className="border-b border-bord bg-page px-5 py-3 text-sm text-second">Choisissez votre profil en haut à droite pour voir les alertes qui vous sont assignées.</div>
        )}
        {isLoading && <Chargement />}
        {error && <div className="p-5"><Erreur erreur={error} /></div>}
        {data && (
          <div className="overflow-x-auto">
            <div className="min-w-[960px]">
              {table.getHeaderGroups().map((hg) => (
                <div key={hg.id} className={cn("grid gap-4 border-b border-bord bg-page px-5 py-2.5 text-[13px] font-medium text-second", COLONNES)}>
                  {hg.headers.map((hd) => (
                    <button key={hd.id} disabled={!hd.column.getCanSort()} onClick={hd.column.getToggleSortingHandler()}
                      className="flex cursor-pointer items-center gap-1 border-0 bg-transparent p-0 text-left text-[13px] font-medium text-second disabled:cursor-default">
                      {flexRender(hd.column.columnDef.header, hd.getContext())}
                      {hd.column.getIsSorted() === "asc" && <span aria-label="tri croissant">↑</span>}
                      {hd.column.getIsSorted() === "desc" && <span aria-label="tri décroissant">↓</span>}
                    </button>
                  ))}
                </div>
              ))}
              {table.getRowModel().rows.map(({ original: l }) => (
                <Link key={l.id} to={lienCompte(l.id)}
                  className={cn("grid items-center gap-4 border-b border-grille px-5 py-3.5 text-sm !text-texte no-underline hover:bg-survol", COLONNES)}>
                  <span className="flex min-w-0 items-center gap-2.5">
                    <Avatar texte={l.nom || l.pseudo} />
                    <span className="min-w-0">
                      <span className="block truncate font-semibold">{l.nom || l.pseudo}</span>
                      <span className="block truncate text-[13px] text-discret">{arobase(l.pseudo, l.plateforme)}</span>
                    </span>
                  </span>
                  <span><BadgePlateforme plateforme={l.plateforme} /></span>
                  <span className="leading-5">{l.raison}{l.n_raisons > 1 && <span className="text-discret"> · +{l.n_raisons - 1}</span>}
                    {l.deja_verifie && <span className="block text-[13px] font-medium text-second">{l.deja_verifie}</span>}</span>
                  <span><BadgeStatut statut={l.statut} /></span>
                  <span className="flex min-w-0 items-center gap-2">
                    {l.assigne ? (
                      <><Avatar texte={l.assigne_nom} taille={24} accent={l.assigne === profil} />
                        <span className="truncate">{l.assigne === profil ? "Vous" : l.assigne_nom}</span></>
                    ) : (
                      <><span className="h-[22px] w-[22px] shrink-0 rounded-full border border-dashed border-eteint" /><span className="text-discret">Personne</span></>
                    )}
                  </span>
                  <span className="text-second tabular">{relatif(l.derniere_publication)}</span>
                </Link>
              ))}
              {lignes.length === 0 && (
                <div className="px-5 py-12 text-center text-[15px] text-second">
                  Aucune alerte pour ce filtre.{" "}
                  <button onClick={() => { setStatut("tous"); setParams({ onglet: "toutes" }); }}
                    className="cursor-pointer border-0 bg-transparent p-0 font-medium text-accent underline">Tout afficher</button>
                </div>
              )}
            </div>
          </div>
        )}
        {data && (
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 text-[13px] text-discret">
            <span>{tri.length === 0 ? "Ordre : à trancher, puis nouvelles, en cours, décidées ; les plus suspectes d'abord. " : "Tri choisi (cliquez sur un titre de colonne pour le changer). "}
              {lignes.length} alerte{lignes.length > 1 ? "s" : ""} affichée{lignes.length > 1 ? "s" : ""} sur {total}
              {plateforme !== "toutes" ? ` · plateforme : ${nomPlateforme(plateforme)}` : ""}
              {table.getPageCount() > 1 ? ` · page ${page.pageIndex + 1} sur ${table.getPageCount()}` : ""}</span>
            <span className="flex gap-2">
              <Bouton taille="sm" disabled={!table.getCanPreviousPage()} onClick={() => table.previousPage()} className="disabled:text-eteint disabled:cursor-default">Précédent</Bouton>
              <Bouton taille="sm" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()} className="disabled:text-eteint disabled:cursor-default">Suivant</Bouton>
            </span>
          </div>
        )}
      </Carte>
    </Page>
  );
}
