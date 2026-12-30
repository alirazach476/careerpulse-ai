"use client";
import { useCallback, useState } from "react";
import { Chart, type Colors, tip } from "@/components/chart";
import { BoxPlot } from "@/components/charts";
import { Heading } from "@/components/shell";
import { Empty, Load, Notes, Panel, Ranges, Tile } from "@/components/ui";
import { full, type Pay, type PayGroup, short, useApi, useFilters } from "@/lib/api";

function Spread({ d }: { d: Pay }) {
  const option = useCallback((c: Colors) => ({
    grid: { left: 48, right: 12, top: 10, bottom: 42 }, tooltip: { trigger: "axis" as const, axisPointer: { type: "shadow" as const, shadowStyle: { opacity: 0.12 } }, ...tip(c), valueFormatter: (v: unknown) => `${full(Number(v))} ads` },
    xAxis: { type: "category" as const, data: d.histogram.map((b) => `${short(b.low)}–${short(b.high)}`), name: `${d.currency} a year`, nameLocation: "middle" as const, nameGap: 28, nameTextStyle: { color: c.soft }, axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisLabel: { color: c.soft, hideOverlap: true } },
    yAxis: { type: "value" as const, splitLine: { lineStyle: { color: c.line } }, axisLabel: { color: c.soft, formatter: (v: number) => short(v) } },
    series: [{ name: "Ads", type: "bar" as const, barCategoryGap: 2, barMaxWidth: 60, data: d.histogram.map((b) => b.ads), itemStyle: { color: c.s1, borderRadius: [4, 4, 0, 0] } }],
  }), [d]);
  return <Chart label="Spread of stated yearly pay" height={270} option={option} />;
}

export default function Page() {
  const f = useFilters(), [currency, setCurrency] = useState<string>(), q = useApi<Pay>("analytics/salaries", { ...f.params, currency });
  const cols = [{ key: "name", label: "Group" }, { key: "ads", label: "Ads", right: true, format: full }, { key: "employers", label: "Employers", right: true, format: full }, { key: "q1", label: "Low quarter", right: true, format: full }, { key: "median", label: "Middle", right: true, format: full }, { key: "q3", label: "High quarter", right: true, format: full }];
  const boxes = (g: PayGroup[], what: string) => g.some((x) => x.p10 != null) ? <BoxPlot label={`Pay spread by ${what}`} format={short} rows={g.map((x) => ({ name: x.name, p10: x.p10, q1: x.q1, median: x.median, q3: x.q3, p90: x.p90, ads: x.ads }))} /> : ranges(g);
  const ranges = (g: PayGroup[]) => <Ranges items={g.map((x) => ({ name: x.name, low: x.q1, mid: x.median, high: x.q3, hint: `${full(x.ads)} ads from ${full(x.employers)} employers` }))} format={short} />;
  return (
    <>
      <Heading title="Pay" text="Yearly pay stated in ads. Few ads state it, so read these as examples and not as going rates." />
      <Load q={q}>{(d) => {
        const known = d.currencies.filter((c) => c.ads >= 30 || c.name === d.currency);
        return (
          <>
            {known.length > 0 && <label className="mb-5 flex items-center gap-2 text-[13px] text-soft">Currency
              <select className="h-9 rounded-lg border border-line bg-card px-2.5 text-ink" value={d.currency} onChange={(e) => setCurrency(e.target.value)}>{known.map((c) => <option key={c.name} value={c.name}>{c.name} ({full(c.ads)} ads)</option>)}</select></label>}
            {!d.total ? <div className="card p-6"><p className="text-center font-medium">Too few ads state their pay here</p><Empty /></div> : (
              <>
                <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-4">
                  <Tile label="Middle pay" value={`${d.currency} ${full(d.total.median)}`} note="half pay more, half less" />
                  <Tile label="Low to high quarter" value={`${short(d.total.q1)} – ${short(d.total.q3)}`} note="the middle half of ads" />
                  <Tile label="Ads with usable pay" value={full(d.total.ads)} /><Tile label="Employers" value={full(d.total.employers)} />
                </div>
                <div className="grid items-start gap-5 lg:grid-cols-2">
                  <Panel title="Spread of pay" note="Number of ads in each pay band" columns={[{ key: "low", label: "From", right: true, format: full }, { key: "high", label: "To", right: true, format: full }, { key: "ads", label: "Ads", right: true, format: full }]} rows={d.histogram}><Spread d={d} /></Panel>
                  <Panel title="By level" note="Box: middle half of ads. Line: middle pay. Whiskers: 10th to 90th percentile" columns={cols} rows={d.by_level}>{boxes(d.by_level, "level")}</Panel>
                  <Panel title="By job field" note="Box: middle half of ads. Line: middle pay. Whiskers: 10th to 90th percentile" columns={cols} rows={d.by_field}>{boxes(d.by_field, "job field")}</Panel>
                  <Panel title="By country" note={`Ads that state pay in ${d.currency}`} columns={cols} rows={d.by_country}>{ranges(d.by_country)}</Panel>
                </div>
              </>)}
            <Notes items={[...d.notes, ...(d.groups_hidden ? [`${d.groups_hidden} small groups are hidden in this view.`] : [])]} />
          </>
        );
      }}</Load>
    </>
  );
}
