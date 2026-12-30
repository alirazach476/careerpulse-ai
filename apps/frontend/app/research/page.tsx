"use client";
import { useCallback } from "react";
import { Chart, type Colors, tip } from "@/components/chart";
import { Heading } from "@/components/shell";
import { Bars, type Column, Load, Panel, Ranges } from "@/components/ui";
import { type Finding, full, month, pct, short, useApi } from "@/lib/api";

const words = (s: string) => { const t = s.replaceAll("_", " "); return t[0].toUpperCase() + t.slice(1); };
const signed = (v: number) => `${v > 0 ? "+" : ""}${pct(v)}`;
const SMALL = new Set(["p", "p_adjusted", "adjusted_p"]);

function number(key: string, v: number): string {
  if (/(^|_)p(_|$)/.test(key) || SMALL.has(key)) return v < 0.001 ? "< 0.001" : v.toFixed(3);
  return Number.isInteger(v) ? full(v) : Math.abs(v) >= 100 ? full(v) : v.toFixed(3);
}

function columns(f: Finding): Column[] {
  const share = f.chart.unit.startsWith("share") || f.chart.kind === "effect";
  return Object.keys(f.rows[0] ?? {}).map((key) => {
    const v = f.rows[0][key], text = typeof v === "string", part = share && !text && !Number.isInteger(v) && !key.startsWith("p_") && Math.abs(v as number) < 2;
    return { key, label: words(key), right: !text, format: text ? (key === "month" ? month : undefined) : part ? (x: number) => pct(x, 1) : (x: number) => number(key, x) };
  });
}

function Line({ f }: { f: Finding }) {
  const option = useCallback((c: Colors) => ({
    grid: { left: 44, right: 16, top: 12, bottom: 24 }, tooltip: { trigger: "axis" as const, ...tip(c), valueFormatter: (v: unknown) => pct(Number(v), 1) },
    xAxis: { type: "category" as const, boundaryGap: false, data: f.rows.map((r) => month(String(r.month))), axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisLabel: { color: c.soft } },
    yAxis: { type: "value" as const, min: 0, splitLine: { lineStyle: { color: c.line } }, axisLabel: { color: c.soft, formatter: (v: number) => pct(v) } },
    series: [{ name: "Share", type: "line" as const, data: f.rows.map((r) => Number(r.share)), symbolSize: 8, lineStyle: { width: 2, color: c.s1 }, itemStyle: { color: c.s1, borderColor: c.card, borderWidth: 2 } }],
  }), [f]);
  return <Chart label={f.question} height={240} option={option} />;
}

function Picture({ f }: { f: Finding }) {
  const { kind, label, value, low, high, unit } = f.chart, rows = f.rows.slice(0, 30), n = (r: Finding["rows"][0], k?: string) => Number(r[k ?? value]);
  const show = kind === "effect" ? signed : unit.startsWith("share") ? (v: number) => pct(v, 1) : short;
  if (kind === "line") return <Line f={f} />;
  if (kind === "share") return <Bars items={rows.map((r) => ({ name: String(r[label]), value: n(r), hint: `${full(n(r, "ads"))} ads` }))} format={(v) => pct(v)} />;
  if (kind === "pairs") return <Bars items={[...rows].sort((a, b) => n(b) - n(a)).slice(0, 15).map((r) => ({ name: `${r.skill_a} + ${r.skill_b}`, value: n(r), hint: String(r.job_field) }))} format={full} />;
  return <Ranges zero={kind === "effect"} format={show} items={rows.map((r) => ({ name: words(String(r[label])), low: n(r, low), mid: n(r), high: n(r, high), hint: `${full(n(r, "ads"))} ads`, faint: kind === "effect" && n(r, "p_adjusted") >= 0.05 }))} />;
}

const KEY: Record<string, string> = { interval: "Dot: value. Line: 95% range", range: "Dot: middle pay. Line: middle half of ads", effect: "Dot: difference in pay. Line: 95% range. Pale: not clear" };

export default function Page() {
  const q = useApi<{ made_at: string; findings: Finding[] }>("analytics/research");
  return (
    <>
      <Heading title="Research" filters={false} text="Eight questions answered with statistical tests. Each answer shows how it was tested and what it cannot tell you." />
      <Load q={q}>{(d) => (
        <div className="space-y-5">
          {d.findings.map((f) => (
            <article key={f.id} className="grid gap-5 card p-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
              <div className="min-w-0">
                <h2 className="text-base font-semibold">{f.question}</h2><p className="mt-2">{f.answer}</p>
                <h3 className="mt-4 text-[13px] font-medium">What this cannot tell you</h3><ul className="mt-1 list-disc space-y-1 pl-4 text-[13px] text-soft">{f.limits.map((l) => <li key={l}>{l}</li>)}</ul>
                <details className="mt-4 text-[13px]"><summary className="cursor-pointer text-accent">How it was tested</summary><p className="mt-2 text-soft">{f.method}</p>
                  <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-4 gap-y-0.5"><dt className="text-soft">Ads used</dt><dd className="num text-right">{full(f.n)}</dd>{Object.entries(f.stats).map(([k, v]) => <div key={k} className="contents"><dt className="text-soft">{words(k)}</dt><dd className="num text-right">{number(k, v)}</dd></div>)}</dl></details>
              </div>
              <Panel className="border-0! p-0!" title={words(f.chart.unit)} note={KEY[f.chart.kind]} columns={columns(f)} rows={f.rows}><Picture f={f} /></Panel>
            </article>))}
          <p className="text-[13px] text-soft">Calculated {new Date(d.made_at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}.</p>
        </div>)}</Load>
    </>
  );
}
