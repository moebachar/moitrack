// Enveloppe Apache ECharts réglée sur le système de design : une teinte (bleu pétrole) et ses nuances,
// trait 2 px sans aire, grille très claire, étiquettes 12 px #646B75, infobulle blanche bordée.
import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { BarChart, HeatmapChart, LineChart, PieChart } from "echarts/charts";
import { CalendarComponent, GridComponent, MarkAreaComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";

echarts.use([LineChart, BarChart, PieChart, HeatmapChart, GridComponent, TooltipComponent, CalendarComponent,
  VisualMapComponent, MarkAreaComponent, SVGRenderer]);

export const TEINTES = ["#155E75", "#3D7F93", "#6FA0B0", "#A6C6D0", "#E6EEF1"];
export const CHALEUR = ["#E6EEF1", "#C3D8DF", "#8DB3C0", "#4E8799", "#155E75"];

export const AXE = {
  axisLabel: { color: "#646B75", fontSize: 12, fontFamily: "Inter Variable, Inter, sans-serif" },
  axisLine: { lineStyle: { color: "#CDD2D8" } },
  axisTick: { show: false },
  splitLine: { lineStyle: { color: "#EEF0F3" } },
};

export const INFOBULLE = {
  backgroundColor: "#FFFFFF",
  borderColor: "#E3E6EA",
  borderWidth: 1,
  padding: [8, 12],
  textStyle: { color: "#1A1D21", fontSize: 13, fontFamily: "Inter Variable, Inter, sans-serif" },
  extraCssText: "box-shadow:0 4px 12px rgba(16,24,40,0.08);border-radius:6px;",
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
    inst.current?.setOption({ animationDuration: 300, textStyle: { fontFamily: "Inter Variable, Inter, sans-serif" }, ...option }, true);
  }, [option]);
  useEffect(() => {
    const i = inst.current;
    if (!i || !onClic) return;
    i.on("click", onClic as never);
    return () => { i.off("click"); };
  }, [onClic]);
  return <div ref={ref} role="img" aria-label={label} style={{ width: "100%", height: hauteur }} />;
}
