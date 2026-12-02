// Accueil : tableau de bord riche mais rangé. Une carte = un message ; chaque carte mène à la page qui va avec.
import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, lienCompte } from "../lib/api";
import { useCtx } from "../lib/contexte";
import { arobase, date, dateHeure, jourCourt, jourLong, nombre, nomPlateforme, relatif } from "../lib/format";
import type { LigneAlerte, Passage, Statut } from "../lib/types";
import { AXE, CHALEUR, Graphique, INFOBULLE, TEINTES } from "../components/Graphique";
import { Avatar, BadgeStatut, BandeauTitre, BoutonLien, Carte, Chargement, Chevron, EnTeteCarte, Erreur, LienTexte, Page, RUBRIQUES } from "../components/ui";
import { Picto, type Rubrique } from "../components/Pictos";

interface DonneesAccueil {
  passage: Passage;
  kpi: { a_traiter: number; nouvelles: number; a_moi: number; a_moi_trancher: number; alertes: number; comptes_retenus: number;
    comptes_analyses: number; operations_recentes: number; operations: number };
  activite: { jour: string; n: number }[];
  statuts: { statut: Statut; libelle: string; n: number }[];
  plateformes: { plateforme: string; n: number }[];
  medias_imites: { nom: string; n: number }[];
  dernieres: LigneAlerte[];
  calendrier: { jour: string; n: number; futur: boolean }[];
  operations: { id: string; date: string; titre: string; resume: string; plateformes: string[] }[];
  n_comptes_courbe: number;
}

// Tuile chiffrée : bordure fine, liseré bas bleu, pictogramme de la rubrique
function Kpi({ vers, titre, valeur, sous, picto }: { vers: string; titre: string; valeur: string; sous: string; picto: Rubrique }) {
  const fond = picto === "profil" ? RUBRIQUES.ia.fond : RUBRIQUES[picto].fond;
  return (
    <Link to={vers} className="col-span-12 flex flex-col gap-1 border border-bord bg-surface px-5 py-5 !text-texte no-underline shadow-[inset_0_-4px_0_#1F2D8F] hover:bg-page sm:col-span-6 sm:px-6 xl:col-span-3">
      <span className="flex items-start justify-between gap-3">
        <span className="text-[15px] font-medium text-second">{titre}</span>
        <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full" style={{ background: fond }}><Picto rubrique={picto} taille={40} fond={fond} /></span>
      </span>
      <span className="text-[34px] leading-[42px] font-bold tabular">{valeur}</span>
      <span className="text-[13px] text-discret">{sous}</span>
    </Link>
  );
}

function Activite({ d }: { d: DonneesAccueil }) {
  const [table, setTable] = useState(false);
  const pic = d.activite.reduce((a, b) => (b.n > a.n ? b : a), d.activite[0]);
  const total = d.activite.reduce((s, x) => s + x.n, 0);
  const option = useMemo(() => ({
    grid: { left: 36, right: 12, top: 16, bottom: 28 },
    tooltip: { ...INFOBULLE, trigger: "axis", axisPointer: { type: "line", lineStyle: { color: "#929292", type: "dashed" } },
      formatter: (p: { axisValue: string; value: number }[]) =>
        `<div style="font-size:12px;color:#666666">${jourLong(p[0].axisValue)}</div><div style="font-weight:600">${p[0].value} publication${p[0].value > 1 ? "s" : ""}</div>` },
    xAxis: { type: "category", data: d.activite.map((x) => x.jour), ...AXE, splitLine: { show: false },
      axisLabel: { ...AXE.axisLabel, formatter: (v: string) => jourCourt(v), interval: 6 } },
    yAxis: { type: "value", ...AXE, axisLine: { show: false }, minInterval: 1 },
    series: [{ type: "line", data: d.activite.map((x) => x.n), smooth: false, symbol: "circle", symbolSize: 6, showSymbol: false,
      lineStyle: { width: 2, color: TEINTES[0] }, itemStyle: { color: TEINTES[0], borderColor: "#fff", borderWidth: 2 } }],
  }), [d.activite]);
  return (
    <Carte className="col-span-12 flex min-w-0 flex-col gap-4 px-4 pt-5 pb-6 sm:px-6 xl:col-span-8" aria-labelledby="t-activite">
      <EnTeteCarte id="t-activite" titre="Activité des comptes signalés"
        message={pic && pic.n > 0 ? <>Pic le {jourCourt(pic.jour)} : {pic.n} publications. {nombre(total)} publications en 30 jours, par les {d.n_comptes_courbe} comptes signalés (humains vérifiés exclus) ; mêmes chiffres que le calendrier.</> : "Aucune publication sur 30 jours."}
        droite={<LienTexte onClick={() => setTable(!table)} aria-expanded={table} className="text-[13px]">{table ? "Masquer les données" : "Voir les données"}</LienTexte>} />
      <Graphique option={option} hauteur={230} label={`Publications par jour des comptes signalés, 30 derniers jours ; pic de ${pic?.n} le ${pic && jourCourt(pic.jour)}.`} />
      {table && (
        <div className="overflow-x-auto border border-bord">
          <table className="w-full border-collapse text-[13px] tabular">
            <tbody>
              <tr>{d.activite.map((x) => <td key={x.jour} className="bg-page px-1.5 py-2 text-right text-second">{x.jour.slice(8)}</td>)}</tr>
              <tr>{d.activite.map((x) => <td key={x.jour} className="border-t border-bord px-1.5 py-2 text-right">{x.n}</td>)}</tr>
            </tbody>
          </table>
        </div>
      )}
    </Carte>
  );
}

function Statuts({ d }: { d: DonneesAccueil }) {
  const nav = useNavigate();
  const total = d.statuts.reduce((s, x) => s + x.n, 0);
  const reste = d.statuts.filter((s) => s.statut !== "decide").reduce((s, x) => s + x.n, 0);
  const option = useMemo(() => ({
    tooltip: { ...INFOBULLE, trigger: "item", formatter: (p: { name: string; value: number }) => `${p.name} : <b>${p.value}</b>` },
    series: [{ type: "pie", radius: ["58%", "82%"], center: ["50%", "50%"], avoidLabelOverlap: false, label: { show: true, position: "center",
      formatter: () => `{n|${total}}\n{l|alertes}`, rich: { n: { fontSize: 28, fontWeight: 600, color: "#161616", lineHeight: 34 }, l: { fontSize: 12, color: "#666666" } } },
      emphasis: { scale: false, label: { show: true } }, itemStyle: { borderColor: "#fff", borderWidth: 2 },
      data: d.statuts.map((s, i) => ({ name: s.libelle, value: s.n, itemStyle: { color: TEINTES[i] } })) }],
  }), [d.statuts, total]);
  return (
    <Carte className="col-span-12 flex min-w-0 flex-col gap-4 px-4 pt-5 pb-6 sm:px-6 md:col-span-6 xl:col-span-4" aria-labelledby="t-statuts">
      <EnTeteCarte id="t-statuts" titre="Statuts des alertes" message={`${reste} alertes sur ${total} restent à traiter.`} />
      <div className="flex flex-1 flex-wrap items-center gap-6">
        <div className="w-[168px]"><Graphique option={option} hauteur={168} label={`Anneau des statuts : ${d.statuts.map((s) => `${s.n} ${s.libelle}`).join(", ")}.`}
          onClic={() => nav("/alertes?onglet=toutes")} /></div>
        <ul className="m-0 flex min-w-[150px] flex-1 list-none flex-col gap-3 p-0 text-sm">
          {d.statuts.map((s, i) => (
            <li key={s.statut} className="flex items-center gap-2.5">
              <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: TEINTES[i] }} />
              <span className="flex-1">{s.libelle}</span><strong className="font-semibold tabular">{s.n}</strong>
            </li>
          ))}
        </ul>
      </div>
    </Carte>
  );
}

function Plateformes({ d }: { d: DonneesAccueil }) {
  const total = d.plateformes.reduce((s, x) => s + x.n, 0);
  const premier = [...d.plateformes].sort((a, b) => b.n - a.n)[0];
  const option = useMemo(() => ({
    grid: { left: 8, right: 8, top: 28, bottom: 24, containLabel: false },
    tooltip: { ...INFOBULLE, trigger: "item", formatter: (p: { name: string; value: number }) => `${p.name} : <b>${p.value.toLocaleString("fr-FR")}</b> publications` },
    xAxis: { type: "category", data: d.plateformes.map((p) => nomPlateforme(p.plateforme)), ...AXE, axisLabel: { ...AXE.axisLabel, fontSize: 13, color: "#3A3A3A" } },
    yAxis: { type: "value", show: false, min: 0 },
    series: [{ type: "bar", barMaxWidth: 48, barMinHeight: 2, data: d.plateformes.map((p) => p.n), itemStyle: { color: TEINTES[0], borderRadius: [4, 4, 0, 0] },
      label: { show: true, position: "top", color: "#161616", fontWeight: 700, fontSize: 14,
        formatter: (p: { dataIndex: number }) => d.plateformes[p.dataIndex].n.toLocaleString("fr-FR") } }],
  }), [d.plateformes]);
  return (
    <Carte className="col-span-12 flex min-w-0 flex-col gap-5 px-4 pt-5 pb-6 sm:px-6 md:col-span-6 xl:col-span-4" aria-labelledby="t-plateformes">
      <EnTeteCarte id="t-plateformes" titre="Publications analysées par plateforme"
        message={premier && total ? `${nomPlateforme(premier.plateforme)} : ${Math.round((100 * premier.n) / total)} % des ${nombre(total)} publications.` : undefined} />
      <Graphique option={option} hauteur={196} label={`Publications par plateforme : ${d.plateformes.map((p) => `${nomPlateforme(p.plateforme)} ${p.n}`).join(", ")}. `} />
      <span className="text-xs text-discret">Publications collectées sur chaque plateforme, tous comptes confondus.</span>
    </Carte>
  );
}

function Medias({ d }: { d: DonneesAccueil }) {
  const max = Math.max(1, ...d.medias_imites.map((m) => m.n));
  const [a, b] = d.medias_imites;
  return (
    <Carte className="col-span-12 flex min-w-0 flex-col gap-[18px] px-4 pt-5 pb-6 sm:px-6 md:col-span-6 xl:col-span-4" aria-labelledby="t-medias">
      <EnTeteCarte id="t-medias" titre="Médias les plus imités"
        message={a ? (b ? `${a.nom} et ${b.nom} reviennent le plus souvent dans les fausses vidéos.` : `${a.nom} revient le plus souvent.`) : "Aucun nom de média lu dans les vidéos."} />
      <div className="flex flex-col gap-3.5">
        {d.medias_imites.map((m) => (
          <Link key={m.nom} to="/preuves" className="flex flex-col gap-1.5 !text-texte no-underline">
            <div className="flex justify-between gap-3 text-sm"><span>{m.nom}</span><span className="font-semibold tabular">{m.n}</span></div>
            <div className="h-2 rounded-full bg-grille"><div className="h-2 rounded-full bg-accent" style={{ width: `${(100 * m.n) / max}%` }} /></div>
          </Link>
        ))}
      </div>
      <div className="text-xs text-discret">Nom du média lu à l'écran dans des vidéos de petits comptes · humains vérifiés exclus</div>
    </Carte>
  );
}

function Dernieres({ d }: { d: DonneesAccueil }) {
  const { profil } = useCtx();
  const a_moi = d.dernieres.filter((l) => profil && l.assigne === profil).length;
  return (
    <Carte className="col-span-12 flex min-w-0 flex-col px-4 pt-5 pb-2 sm:px-6 md:col-span-6 xl:col-span-4" aria-labelledby="t-dernieres">
      <div className="pb-2.5">
        <EnTeteCarte id="t-dernieres" titre="5 dernières alertes"
          message={a_moi ? `${a_moi} vous ${a_moi > 1 ? "sont assignées" : "est assignée"}.` : "Classées par dernière publication."}
          droite={<Link to="/alertes" className="text-[13px] font-medium">Tout voir</Link>} />
      </div>
      {d.dernieres.map((l) => (
        <Link key={l.id} to={lienCompte(l.id)} className="-mx-2 flex items-center gap-3 border-t border-grille px-2 py-2.5 !text-texte no-underline hover:bg-survol">
          <Avatar texte={l.nom || l.pseudo} />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-semibold">{arobase(l.pseudo, l.plateforme)}</span>
            <span className="block truncate text-[13px] text-discret">
              {nomPlateforme(l.plateforme)} · {relatif(l.derniere_publication)}{profil && l.assigne === profil ? " · à vous" : ""}
            </span>
          </span>
          <BadgeStatut statut={l.statut} />
        </Link>
      ))}
    </Carte>
  );
}

function Calendrier({ d }: { d: DonneesAccueil }) {
  const [survol, setSurvol] = useState<number | null>(null);
  const reels = d.calendrier.filter((c) => !c.futur);
  const max = Math.max(1, ...reels.map((c) => c.n));
  const pic = reels.reduce((a, b) => (b.n > a.n ? b : a), reels[0]);
  const teinte = (n: number) => (n === 0 ? "#F6F6F6" : CHALEUR[Math.min(4, Math.floor((4 * n) / max + 0.0001) || 0)]);
  const semaines = Math.ceil(d.calendrier.length / 7);
  // étiquettes de mois au-dessus de la première semaine de chaque mois
  const mois: { col: number; lib: string }[] = [];
  for (let s = 0; s < semaines; s++) {
    const j = d.calendrier[s * 7];
    if (!j) continue;
    const lib = date(j.jour, false).split(" ")[1];
    if (!mois.length || mois[mois.length - 1].lib !== lib) mois.push({ col: s, lib });
  }
  const info = survol !== null ? d.calendrier[survol] : null;
  return (
    <Carte className="col-span-12 flex min-w-0 flex-col gap-4 px-4 pt-5 pb-6 sm:px-6 xl:col-span-6" aria-labelledby="t-calendrier">
      <EnTeteCarte id="t-calendrier" titre="Publications suspectes"
        message={pic && pic.n ? `Jour le plus chargé : ${jourLong(pic.jour)}, ${pic.n} publications.` : "Aucune publication suspecte sur la période."} />
      <div className="overflow-x-auto">
        <div className="mb-1.5 grid gap-x-[5px] text-xs text-discret" style={{ gridTemplateColumns: `40px repeat(${semaines}, 30px)` }}>
          <span />
          {Array.from({ length: semaines }).map((_, s) => <span key={s}>{mois.find((m) => m.col === s)?.lib ?? ""}</span>)}
        </div>
        <div className="grid gap-[5px]" onMouseLeave={() => setSurvol(null)}
          style={{ gridAutoFlow: "column", gridTemplateRows: "repeat(7, 30px)", gridTemplateColumns: "40px", gridAutoColumns: "30px" }}>
          {["lun.", "", "mer.", "", "ven.", "", "dim."].map((j, i) => <span key={i} className="flex items-center text-xs text-discret">{j}</span>)}
          {d.calendrier.map((c, i) => (
            <button key={c.jour} disabled={c.futur} onMouseEnter={() => setSurvol(i)} onFocus={() => setSurvol(i)}
              aria-label={c.futur ? "Jour à venir" : `${jourLong(c.jour)} : ${c.n} publications suspectes`}
              className="h-[30px] w-[30px] cursor-default rounded-[4px] border-0 p-0"
              style={{ background: c.futur ? "transparent" : teinte(c.n),
                boxShadow: c.futur ? "inset 0 0 0 1px #DDDDDD" : survol === i ? "0 0 0 2px #161616" : "none" }} />
          ))}
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 text-[13px] text-second">
        <span className="tabular">{info && !info.futur ? `${jourLong(info.jour)} : ${info.n} publications suspectes` : "Survolez une case pour voir le détail."}</span>
        <span className="flex items-center gap-1 text-discret">Moins
          {CHALEUR.map((c) => <span key={c} className="h-3.5 w-3.5 rounded-[3px]" style={{ background: c }} />)}Plus</span>
      </div>
    </Carte>
  );
}

function Frise({ d }: { d: DonneesAccueil }) {
  const ops = d.operations;
  if (!ops.length) return null;
  const fin = new Date(d.passage.exporte_le).getTime();
  const debut = Math.min(...ops.map((o) => new Date(o.date).getTime()), fin - 30 * 86400000);
  const pos = (t: number) => (100 * (t - debut)) / (fin - debut || 1);
  const graduations = [0, 0.25, 0.5, 0.75, 1].map((f) => debut + f * (fin - debut));
  const recentes = d.kpi.operations_recentes;
  return (
    <Carte className="col-span-12 flex min-w-0 flex-col gap-4 px-4 pt-5 pb-6 sm:px-6 xl:col-span-6" aria-labelledby="t-frise">
      <EnTeteCarte id="t-frise" titre="Opérations récentes"
        message={ops.length === recentes
          ? `${recentes} opération${recentes > 1 ? "s" : ""} documentée${recentes > 1 ? "s" : ""} par les experts dans les 30 derniers jours, toutes ci-dessous.`
          : `Aucune opération documentée dans les 30 derniers jours ; voici les ${ops.length} plus récentes.`}
        droite={<Link to="/operations" className="text-[13px] font-medium">Toutes</Link>} />
      <div className="flex flex-col">
        <div className="grid grid-cols-1 pb-1.5 sm:grid-cols-[minmax(0,240px)_minmax(0,1fr)]">
          <span className="hidden sm:block" />
          <span className="relative h-[18px] text-xs text-discret">
            {graduations.map((t, i) => (
              <span key={i} className="absolute whitespace-nowrap" style={{ left: `${pos(t)}%`, transform: i === 0 ? "none" : i === 4 ? "translateX(-100%)" : "translateX(-50%)" }}>
                {date(new Date(t).toISOString(), false)}
              </span>
            ))}
          </span>
        </div>
        {ops.map((o) => {
          const t = new Date(o.date).getTime();
          const active = fin - t <= 30 * 86400000;
          return (
            <Link key={o.id} to={`/operations/${o.id}`} className="grid grid-cols-1 items-center gap-1.5 border-t border-grille py-2 !text-texte no-underline hover:bg-survol sm:grid-cols-[minmax(0,240px)_minmax(0,1fr)] sm:gap-3">
              <span className="flex min-w-0 flex-col" title={`${o.titre} — ${o.resume}`}>
                <span className="line-clamp-2 text-sm leading-5 font-bold">{o.titre}</span>
                <span className="truncate text-xs text-discret">{date(o.date, false)} · {o.resume}</span>
              </span>
              <span className="relative h-3 rounded-full bg-puce">
                <span className="absolute top-0 bottom-0 rounded-full" style={{ left: `calc(${pos(t)}% - 6px)`, width: 12, background: active ? TEINTES[0] : TEINTES[3] }} />
              </span>
            </Link>
          );
        })}
      </div>

    </Carte>
  );
}

export default function Accueil() {
  const { plateforme, session, lecteur, peutAgir } = useCtx();
  const { data: d, error, isLoading } = useQuery({
    queryKey: ["accueil", plateforme], queryFn: () => api.get<DonneesAccueil>(`/api/accueil?plateforme=${plateforme}`),
  });
  const moi = session?.moi;
  return (
    <>
    <BandeauTitre rubrique="accueil" titre={moi ? `Bonjour ${moi.nom}` : "Bonjour"}
      sous={d ? <>Voici l'essentiel de la dernière analyse, le {dateHeure(d.passage.exporte_le)} — {nombre(d.kpi.comptes_analyses)} comptes examinés.</> : " "}
      actions={<>
        <BoutonLien to="/ia" taille="lg">Poser une question à l'IA</BoutonLien>
        <BoutonLien to={moi && peutAgir ? "/alertes?onglet=moi" : "/alertes"} variante="primaire" taille="lg">
          {moi && peutAgir ? "Commencer par mes alertes" : "Voir les alertes"}<Chevron />
        </BoutonLien>
      </>} />
    <Page>
      {isLoading && <Chargement />}
      {error && <Erreur erreur={error} />}
      {d && (
        <div className="grid grid-cols-12 gap-4 sm:gap-5">
          <Kpi picto="alertes" vers="/alertes" titre="Alertes à traiter" valeur={nombre(d.kpi.a_traiter)} sous={`dont ${d.kpi.nouvelles} nouvelles, sur ${d.kpi.alertes} alertes`} />
          <Kpi picto="profil" vers="/alertes?onglet=moi" titre="Alertes à moi" valeur={moi && !lecteur ? nombre(d.kpi.a_moi) : "—"}
            sous={lecteur ? "profil Lecteur : consultation seulement" : moi ? (d.kpi.a_moi_trancher ? `dont ${d.kpi.a_moi_trancher} à trancher` : "assignées à vous") : "choisissez votre profil en haut à droite"} />
          <Kpi picto="reseau" vers="/reseau" titre="Comptes retenus" valeur={nombre(d.kpi.comptes_retenus)} sous={`sur ${nombre(d.kpi.comptes_analyses)} comptes analysés`} />
          <Kpi picto="operations" vers="/operations" titre="Opérations récentes" valeur={nombre(d.kpi.operations_recentes)} sous={`sur ${d.kpi.operations} documentées en 2026`} />
          <Activite d={d} />
          <Statuts d={d} />
          <Plateformes d={d} />
          <Medias d={d} />
          <Dernieres d={d} />
          <Calendrier d={d} />
          <Frise d={d} />
        </div>
      )}
    </Page>
    </>
  );
}
