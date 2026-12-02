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
import { Avatar, BadgePlateforme, BadgeStatut, BandeauTitre, Bouton, Carte, Chargement, Chevron, Erreur, Onglets, Page, Segmente, cn, libelleStatut } from "../components/ui";

type Onglet = "traiter" | "moi" | "toutes";
const ONGLETS: { id: Onglet; lib: string }[] = [{ id: "traiter", lib: "À traiter" }, { id: "moi", lib: "À moi" }, { id: "toutes", lib: "Toutes" }];
const COLONNES = "md:grid-cols-[2fr_0.9fr_3fr_1.25fr_1.3fr_0.9fr]";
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

  const assigne = (l: LigneAlerte) => l.assigne ? (
    <><Avatar texte={l.assigne_nom} taille={24} accent={l.assigne === profil} />
      <span className="truncate">{l.assigne === profil ? "Vous" : l.assigne_nom}</span></>
  ) : (
    <><span className="h-[22px] w-[22px] shrink-0 rounded-full border border-dashed border-eteint" /><span className="text-discret">Personne</span></>
  );

  return (
    <>
    <BandeauTitre rubrique="alertes" titre="Alertes" ariane={[{ lib: "Accueil", vers: "/" }, { lib: "Alertes" }]}
      sous={data ? <>{data.totaux.toutes} comptes signalés par la dernière analyse. Ouvrez une ligne pour voir pourquoi le compte est signalé.</> : " "}
      actions={peutAgir && <Bouton variante="primaire" taille="lg" onClick={ouvrirProchaine}>Ouvrir ma prochaine alerte<Chevron /></Bouton>} />
    <Page>
      <Carte>
        <div className="flex flex-wrap items-end justify-between gap-3 border-b border-bord px-3 pt-3 sm:px-5">
          <Onglets label="Filtrer les alertes" actif={onglet} onChange={(o) => setParams({ onglet: o })}
            onglets={ONGLETS.map((o) => ({ id: o.id, lib: o.lib, total: data?.totaux[o.id] ?? "" }))} />
          <div className="w-full pb-2.5 lg:w-auto">
            <Segmente label="Statut" valeur={statut} onChange={setStatut}
              options={[{ val: "tous", lib: "Tous les statuts" }, ...(["nouveau", "en_cours", "a_trancher", "decide"] as Statut[]).map((s) => ({ val: s, lib: libelleStatut(s) }))]} />
          </div>
        </div>
        {onglet === "moi" && !profil && (
          <div className="border-b border-bord bg-page px-5 py-3 text-sm text-second">Choisissez votre profil en haut de la page pour voir les alertes qui vous sont assignées.</div>
        )}
        {isLoading && <Chargement />}
        {error && <div className="p-5"><Erreur erreur={error} /></div>}
        {data && (
          <div>
            {table.getHeaderGroups().map((hg) => (
              <div key={hg.id} className={cn("hidden gap-4 border-b border-bord bg-page px-5 py-2.5 text-[13px] font-medium text-second md:grid", COLONNES)}>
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
              <Link key={l.id} to={lienCompte(l.id)} className="block border-b border-grille px-4 py-3.5 text-sm !text-texte no-underline hover:bg-survol md:px-5">
                {/* petit écran : une carte empilée */}
                <span className="flex flex-col gap-2 md:hidden">
                  <span className="flex items-start justify-between gap-3">
                    <span className="flex min-w-0 items-center gap-2.5">
                      <Avatar texte={l.nom || l.pseudo} />
                      <span className="min-w-0">
                        <span className="block truncate font-bold">{l.nom || l.pseudo}</span>
                        <span className="block truncate text-[13px] text-discret">{arobase(l.pseudo, l.plateforme)}</span>
                      </span>
                    </span>
                    <BadgeStatut statut={l.statut} />
                  </span>
                  <span className="leading-5">{l.raison}{l.n_raisons > 1 && <span className="text-discret"> · +{l.n_raisons - 1}</span>}
                    {l.deja_verifie && <span className="block text-[13px] font-bold text-second">{l.deja_verifie}</span>}</span>
                  <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-[13px] text-second">
                    <BadgePlateforme plateforme={l.plateforme} petit />
                    <span className="flex min-w-0 items-center gap-1.5">{assigne(l)}</span>
                    <span className="tabular">{relatif(l.derniere_publication)}</span>
                  </span>
                </span>
                {/* écran large : la liste de travail en 6 colonnes */}
                <span className={cn("hidden items-center gap-4 md:grid", COLONNES)}>
                  <span className="flex min-w-0 items-center gap-2.5">
                    <Avatar texte={l.nom || l.pseudo} />
                    <span className="min-w-0">
                      <span className="block truncate font-bold">{l.nom || l.pseudo}</span>
                      <span className="block truncate text-[13px] text-discret">{arobase(l.pseudo, l.plateforme)}</span>
                    </span>
                  </span>
                  <span><BadgePlateforme plateforme={l.plateforme} /></span>
                  <span className="leading-5">{l.raison}{l.n_raisons > 1 && <span className="text-discret"> · +{l.n_raisons - 1}</span>}
                    {l.deja_verifie && <span className="block text-[13px] font-bold text-second">{l.deja_verifie}</span>}</span>
                  <span><BadgeStatut statut={l.statut} /></span>
                  <span className="flex min-w-0 items-center gap-2">{assigne(l)}</span>
                  <span className="text-second tabular">{relatif(l.derniere_publication)}</span>
                </span>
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
        )}
        {data && (
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 text-[13px] text-discret sm:px-5">
            <span>{tri.length === 0 ? "Ordre : à trancher, puis nouvelles, en cours, décidées ; les plus suspectes d'abord. " : "Tri choisi (cliquez sur un titre de colonne pour le changer). "}
              {lignes.length} alerte{lignes.length > 1 ? "s" : ""} affichée{lignes.length > 1 ? "s" : ""} sur {total}
              {plateforme !== "toutes" ? ` · plateforme : ${nomPlateforme(plateforme)}` : ""}
              {table.getPageCount() > 1 ? ` · page ${page.pageIndex + 1} sur ${table.getPageCount()}` : ""}</span>
            <span className="flex gap-2">
              <Bouton taille="sm" disabled={!table.getCanPreviousPage()} onClick={() => table.previousPage()}>Précédent</Bouton>
              <Bouton taille="sm" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()}>Suivant</Bouton>
            </span>
          </div>
        )}
      </Carte>
    </Page>
    </>
  );
}
