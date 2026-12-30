"use client";
import { useCallback } from "react";
import { cat, Chart, type Colors, esc, tip } from "./chart";
import { full, short } from "@/lib/api";

type Opt = Parameters<typeof Chart>[0]["option"];

/** flows between two or three columns of categories (for example field to level to work mode) */
export function Sankey({ links, height = 380, label, onPick }: { links: { source: string; target: string; ads: number }[]; height?: number; label: string; onPick?: (n: string) => void }) {
  const option = useCallback<Opt>((c: Colors) => {
    const names = [...new Set(links.flatMap((l) => [l.source, l.target]))], colors = cat(c);
    const first = new Set(links.map((l) => l.source));
    return {
      tooltip: { trigger: "item", ...tip(c), formatter: (p: unknown) => { const d = (p as { data: { source?: string; target?: string; value: number; name: string }; dataType: string }); return d.dataType === "edge" ? `${esc(d.data.source)} → ${esc(d.data.target)}<br/><b>${full(d.data.value)}</b> ads` : `${esc(d.data.name)}`; } },
      series: [{ type: "sankey", left: 8, right: "24%", top: 8, bottom: 8, nodeWidth: 14, nodeGap: 8, draggable: false, emphasis: { focus: "adjacency" }, lineStyle: { color: "gradient", opacity: 0.32, curveness: 0.5 },
        label: { color: c.ink, fontSize: 11, formatter: "{b}" }, data: names.map((n, i) => ({ name: n, itemStyle: { color: first.has(n) ? colors[i % colors.length] : c.soft } })),
        links: links.map((l) => ({ source: l.source, target: l.target, value: l.ads })) }],
    };
  }, [links]);
  return <Chart label={label} height={height} option={option} onPick={onPick} />;
}

/** a network of skills: size = ads naming the skill, line width = ads naming both */
export function Network({ nodes, links, height = 380, label }: { nodes: { name: string; value: number; group?: number }[]; links: { a: string; b: string; together: number }[]; height?: number; label: string }) {
  const option = useCallback<Opt>((c: Colors) => {
    const top = Math.max(...nodes.map((n) => n.value), 1), w = Math.max(...links.map((l) => l.together), 1), colors = cat(c);
    return {
      tooltip: { ...tip(c), formatter: (p: unknown) => { const d = p as { dataType: string; data: { name?: string; value?: number; source?: string; target?: string } }; return d.dataType === "edge" ? `${esc(d.data.source)} + ${esc(d.data.target)}<br/><b>${full(d.data.value ?? 0)}</b> ads name both` : `${esc(d.data.name)}<br/><b>${full(d.data.value ?? 0)}</b> ads`; } },
      series: [{ type: "graph", layout: "force", roam: true, draggable: true, force: { repulsion: 520, edgeLength: [90, 200], gravity: 0.06 }, emphasis: { focus: "adjacency", lineStyle: { width: 4 } },
        label: { show: true, position: "right", color: c.ink, fontSize: 11 },
        data: nodes.map((n) => ({ name: n.name, value: n.value, symbolSize: 10 + 26 * Math.sqrt(n.value / top), itemStyle: { color: colors[(n.group ?? 0) % colors.length], borderColor: c.card, borderWidth: 2 } })),
        links: links.map((l) => ({ source: l.a, target: l.b, value: l.together, lineStyle: { width: 0.6 + 4.4 * (l.together / w), color: c.soft, opacity: 0.35, curveness: 0.1 } })) }],
    };
  }, [nodes, links]);
  return <Chart label={label} height={height} option={option} />;
}

export type BoxRow = { name: string; p10: number | null | undefined; q1: number; median: number; q3: number; p90: number | null | undefined; ads: number };
/** the middle half of pay (box), the median (line) and the 10th to 90th percentile (whiskers) */
export function BoxPlot({ rows, format, height, label }: { rows: BoxRow[]; format: (n: number) => string; height?: number; label: string }) {
  const data = rows.filter((r) => r.p10 != null && r.p90 != null);
  const option = useCallback<Opt>((c: Colors) => ({
    grid: { left: 150, right: 24, top: 8, bottom: 28 },
    tooltip: { trigger: "item", ...tip(c), formatter: (p: unknown) => { const r = data[(p as { dataIndex: number }).dataIndex]; return `<b>${esc(r.name)}</b><br/>${full(r.ads)} ads<br/>Middle half: ${format(r.q1)} to ${format(r.q3)}<br/>Median: <b>${format(r.median)}</b><br/>10th to 90th percentile: ${format(r.p10!)} to ${format(r.p90!)}`; } },
    xAxis: { type: "value", splitLine: { lineStyle: { color: c.line } }, axisLabel: { color: c.soft, formatter: (v: number) => short(v) } },
    yAxis: { type: "category", data: data.map((r) => r.name), inverse: true, axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisLabel: { color: c.ink, width: 140, overflow: "truncate" } },
    series: [{ type: "boxplot", boxWidth: [8, 16], data: data.map((r) => [r.p10!, r.q1, r.median, r.q3, r.p90!]), itemStyle: { color: c.wash, borderColor: c.s1, borderWidth: 1.5 }, emphasis: { itemStyle: { borderWidth: 2.5 } } }],
  }), [data, format]);
  return <Chart label={label} height={height ?? Math.max(160, data.length * 30 + 40)} option={option} />;
}

export function Donut({ items, height = 240, label, format = full }: { items: { name: string; value: number }[]; height?: number; label: string; format?: (n: number) => string }) {
  const option = useCallback<Opt>((c: Colors) => ({
    tooltip: { trigger: "item", ...tip(c), valueFormatter: (v: unknown) => format(Number(v)) },
    legend: { bottom: 0, left: "center", icon: "circle", itemWidth: 9, itemHeight: 9, itemGap: 10, textStyle: { color: c.ink, fontSize: 12 } },
    series: [{ type: "pie", radius: ["42%", "64%"], center: ["50%", "40%"], padAngle: 2, itemStyle: { borderRadius: 4, borderColor: c.card, borderWidth: 2 }, label: { show: false }, emphasis: { scaleSize: 4 },
      data: items.map((i, k) => ({ ...i, itemStyle: { color: cat(c)[k % 6] } })) }],
  }), [items, format]);
  return <Chart label={label} height={height} option={option} />;
}

export function Treemap({ items, height = 300, label, onPick }: { items: { name: string; value: number }[]; height?: number; label: string; onPick?: (n: string) => void }) {
  const option = useCallback<Opt>((c: Colors) => ({
    tooltip: { ...tip(c), formatter: (p: unknown) => { const d = p as { name: string; value: number }; return `${esc(d.name)}<br/><b>${full(d.value)}</b> ads`; } },
    series: [{ type: "treemap", roam: false, nodeClick: false, breadcrumb: { show: false }, left: 0, right: 0, top: 0, bottom: 0, itemStyle: { borderColor: c.card, borderWidth: 2, gapWidth: 2, borderRadius: 4 },
      label: { color: "#fff", fontSize: 12, formatter: "{b}", overflow: "truncate" }, upperLabel: { show: false },
      data: items.map((i, k) => ({ ...i, itemStyle: { color: cat(c)[k % 6], opacity: 0.92 } })) }],
  }), [items]);
  return <Chart label={label} height={height} option={option} onPick={onPick} />;
}

/** compare several employers on the same measures; each axis is scaled so the largest value of the group fills it */
export function RadarCompare({ axes, series, height = 340, label }: { axes: string[]; series: { name: string; values: number[]; raw: string[] }[]; height?: number; label: string }) {
  const option = useCallback<Opt>((c: Colors) => ({
    tooltip: { ...tip(c), formatter: (p: unknown) => { const d = p as { name: string; dataIndex: number }, r = series.find((x) => x.name === d.name); return r ? `<b>${esc(r.name)}</b><br/>${axes.map((a, i) => `${esc(a)}: <b>${esc(r.raw[i])}</b>`).join("<br/>")}` : ""; } }, legend: { bottom: 0, icon: "circle", itemWidth: 9, itemHeight: 9, textStyle: { color: c.ink } },
    radar: { indicator: axes.map((a) => ({ name: a, max: 100 })), radius: "62%", splitLine: { lineStyle: { color: c.line } }, splitArea: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisName: { color: c.soft } },
    series: [{ type: "radar", symbolSize: 5, areaStyle: { opacity: 0.08 }, data: series.map((s, i) => ({ name: s.name, value: s.values, lineStyle: { color: cat(c)[i % 6], width: 2 }, itemStyle: { color: cat(c)[i % 6] }, areaStyle: { color: cat(c)[i % 6], opacity: 0.1 } })) }],
  }), [axes, series]);
  return <Chart label={label} height={height} option={option} />;
}

/** a network where every node can carry a field name (used for the role map); clicking a node reports its key */
export function RoleMap({ nodes, links, height = 560, label, onPick }: { nodes: { key: string; label: string; ads: number; field: string }[]; links: { a: string; b: string; similarity: number }[]; height?: number; label: string; onPick?: (key: string) => void }) {
  const fields = [...new Set(nodes.map((n) => n.field))];
  const option = useCallback<Opt>((c: Colors) => {
    const top = Math.max(...nodes.map((n) => n.ads), 1), colors = cat(c);
    return {
      tooltip: { ...tip(c), formatter: (p: unknown) => { const d = p as { dataType: string; data: { name?: string; value?: number; field?: string; source?: string; target?: string } }; return d.dataType === "edge" ? `${esc(d.data.source)} and ${esc(d.data.target)}<br/>similarity <b>${(d.data.value ?? 0).toFixed(2)}</b>` : `<b>${esc(d.data.name)}</b><br/>${esc(d.data.field)}<br/>${full(d.data.value ?? 0)} ads that name skills`; } },
      legend: { type: "scroll", bottom: 0, icon: "circle", itemWidth: 9, itemHeight: 9, textStyle: { color: c.ink, fontSize: 11 }, data: fields },
      series: [{ type: "graph", layout: "force", roam: true, draggable: true, top: 8, bottom: 44, left: 8, right: 8, zoom: 1.0, force: { repulsion: 200, edgeLength: [45, 120], gravity: 0.22 }, emphasis: { focus: "adjacency" }, label: { show: true, position: "right", fontSize: 10, color: c.ink, formatter: (p: unknown) => ((p as { value: number }).value > top * 0.12 ? (p as { name: string }).name : "") },
        categories: fields.map((f) => ({ name: f })),
        data: nodes.map((n) => ({ id: n.key, name: n.label, value: n.ads, field: n.field, category: fields.indexOf(n.field), symbolSize: 8 + 26 * Math.sqrt(n.ads / top), itemStyle: { color: colors[fields.indexOf(n.field) % colors.length], borderColor: c.card, borderWidth: 1.5 } })),
        links: links.map((l) => ({ source: l.a, target: l.b, value: l.similarity, lineStyle: { width: 0.5 + 3 * (l.similarity - 0.6) * 2.5, color: c.soft, opacity: 0.35 } })) }],
    };
  }, [nodes, links, fields]);
  return <Chart label={label} height={height} option={option} onPick={onPick ? (name) => { const n = nodes.find((x) => x.label === name); if (n) onPick(n.key); } : undefined} />;
}
