// Enveloppe Apache ECharts réglée sur le système de design v3 : une seule teinte (bleu moitrack) déclinée,
// trait 2 px sans aire, grille très claire, étiquettes 12 px, infobulle blanche bordée, coins droits.
import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { BarChart, HeatmapChart, LineChart, PieChart } from "echarts/charts";
import { CalendarComponent, GridComponent, MarkAreaComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";

echarts.use([LineChart, BarChart, PieChart, HeatmapChart, GridComponent, TooltipComponent, CalendarComponent,
  VisualMapComponent, MarkAreaComponent, SVGRenderer]);

export const TEINTES = ["#1F2D8F", "#4C58A8", "#7F89C9", "#B9BFE6", "#ECEEFA"];
export const CHALEUR = ["#ECEEFA", "#C9CEF0", "#97A0DB", "#5A66B8", "#1F2D8F"];

export const AXE = {
  axisLabel: { color: "#666666", fontSize: 12, fontFamily: "Public Sans Variable, Public Sans, Arial, sans-serif" },
  axisLine: { lineStyle: { color: "#CECECE" } },
  axisTick: { show: false },
  splitLine: { lineStyle: { color: "#EEEEEE" } },
};

export const INFOBULLE = {
  backgroundColor: "#FFFFFF",
  borderColor: "#DDDDDD",
  borderWidth: 1,
  padding: [8, 12],
  textStyle: { color: "#161616", fontSize: 13, fontFamily: "Public Sans Variable, Public Sans, Arial, sans-serif" },
  extraCssText: "box-shadow:0 4px 12px rgba(16,24,40,0.08);border-radius:0;",
};

export function Graphique({ option, hauteur = 220, label, onClic }:
  { option: echarts.EChartsCoreOption; hauteur?: number; label: string; onClic?: (p: { name?: string; data?: unknown; dataIndex?: number }) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const inst = useRef<echarts.ECharts | null>(null);
  useEffect(() => {
    if (!ref.current) return;
    inst.current = echarts.init(ref.current, undefined, { renderer: "svg" });
    const ro = new ResizeObserver(() => inst.current?.resize());
    ro.observe(ref.current);
    return () => { ro.disconnect(); inst.current?.dispose(); inst.current = null; };
  }, []);
  useEffect(() => {
    inst.current?.setOption({ animationDuration: 300, textStyle: { fontFamily: "Public Sans Variable, Public Sans, Arial, sans-serif" }, ...option }, true);
  }, [option]);
  useEffect(() => {
    const i = inst.current;
    if (!i || !onClic) return;
    i.on("click", onClic as never);
    return () => { i.off("click"); };
  }, [onClic]);
  return <div ref={ref} role="img" aria-label={label} style={{ width: "100%", height: hauteur }} />;
}
