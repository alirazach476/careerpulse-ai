"use client";
import { BarChart, BoxplotChart, GraphChart, HeatmapChart, LineChart, MapChart, PieChart, RadarChart, SankeyChart, ScatterChart, TreemapChart } from "echarts/charts";
import { DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, RadarComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import type { EChartsOption } from "echarts";
import { useEffect, useRef } from "react";
import { useTheme } from "./shell";

echarts.use([BarChart, BoxplotChart, GraphChart, HeatmapChart, LineChart, MapChart, PieChart, RadarChart, SankeyChart, ScatterChart, TreemapChart, DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, RadarComponent, TooltipComponent, VisualMapComponent, SVGRenderer]);
export { echarts };

export type Colors = Record<"ink" | "soft" | "line" | "card" | "s1" | "s2" | "s3" | "s4" | "s5" | "s6" | "wash" | "map0" | "map1" | "map2" | "map3" | "map4", string>;

function colors(): Colors {
  const s = getComputedStyle(document.documentElement), v = (n: string) => s.getPropertyValue(n).trim();
  return { ink: v("--ink"), soft: v("--soft"), line: v("--line"), card: v("--card"), s1: v("--s1"), s2: v("--s2"), s3: v("--s3"), s4: v("--s4"), s5: v("--s5"), s6: v("--s6"), wash: v("--wash"), map0: v("--map-0"), map1: v("--map-1"), map2: v("--map-2"), map3: v("--map-3"), map4: v("--map-4") };
}

export const cat = (c: Colors) => [c.s1, c.s2, c.s3, c.s4, c.s5, c.s6];
export const esc = (s: unknown) => echarts.format.encodeHTML(String(s));

export function Chart({ option, height, label, onPick }: { option: (c: Colors) => EChartsOption; height: number; label: string; onPick?: (name: string) => void }) {
  const box = useRef<HTMLDivElement>(null), chart = useRef<echarts.ECharts | null>(null), pick = useRef(onPick);
  const { theme } = useTheme();
  useEffect(() => { pick.current = onPick; });   // the latest click handler, read by the chart events
  useEffect(() => {
    const c = echarts.init(box.current!, null, { renderer: "svg" });
    chart.current = c;
    c.on("click", (p) => { if (p.name) pick.current?.(p.name); });
    const watch = new ResizeObserver(() => c.resize());
    watch.observe(box.current!);
    return () => { watch.disconnect(); c.dispose(); };
  }, []);
  useEffect(() => {
    const c = colors(), still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    chart.current?.setOption({
      animation: !still, animationDuration: 300, textStyle: { fontFamily: getComputedStyle(document.body).fontFamily, color: c.soft }, ...option(c),
    }, true);
  }, [option, theme]);
  return <div ref={box} role="img" aria-label={`${label}. The table button above shows the same numbers.`} style={{ height }} className="w-full" />;
}

export const tip = (c: Colors) => ({ backgroundColor: c.card, borderColor: c.line, textStyle: { color: c.ink, fontSize: 12 }, extraCssText: "box-shadow:0 4px 16px rgb(0 0 0/.12);border-radius:8px" });
