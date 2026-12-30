"use client";
import { useCallback } from "react";
import { Chart, tip } from "@/components/chart";
import { Donut, Sankey, Treemap } from "@/components/charts";
import { Briefcase, Building2, Home, MapPin, Sprout, Wallet } from "lucide-react";
import { Heading } from "@/components/shell";
import { Bars, Load, Notes, Panel, Tile, Warning } from "@/components/ui";
import { type Flows, full, month, type Overview, pct, short, type Trends, useApi, useFilters } from "@/lib/api";

const ADS = { key: "ads", label: "Ads", right: true, format: full };
const SERIES = [["open", "Confirmed open", "s1"], ["unknown", "Not known to be closed", "s3"], ["closed", "Closed", "s2"]] as const;

function Posted({ data }: { data: Trends }) {
  const option = useCallback((c: Parameters<Parameters<typeof Chart>[0]["option"]>[0]) => ({
    grid: { left: 48, right: 8, top: 34, bottom: 24 }, legend: { top: 0, left: 0, itemWidth: 10, itemHeight: 10, textStyle: { color: c.soft } },
    tooltip: { trigger: "axis" as const, axisPointer: { type: "shadow" as const, shadowStyle: { opacity: 0.12 } }, ...tip(c), valueFormatter: (v: unknown) => full(Number(v)) },
    xAxis: { type: "category" as const, data: data.months.map((m) => month(m.month)), axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisLabel: { color: c.soft } },
    yAxis: { type: "value" as const, splitLine: { lineStyle: { color: c.line } }, axisLabel: { color: c.soft, formatter: (v: number) => short(v) } },
    series: SERIES.map(([k, name, col]) => ({ name, type: "bar" as const, stack: "a", barMaxWidth: 24, data: data.months.map((m) => m[k]), itemStyle: { color: c[col], borderColor: c.card, borderWidth: 1 } })),
  }), [data]);
  return <Chart label="Ads by month posted" height={260} option={option} />;
}

export default function Page() {
  const f = useFilters(), q = useApi<Overview>("analytics/overview", f.params), t = useApi<Trends>("analytics/trends", { country: f.country, field: f.field }), all = useApi<Overview>("analytics/overview", { status: f.status }), fl = useApi<Flows>("analytics/flows", f.params);
  return (
    <>
      <Heading title="Market overview" text="The job ads we hold, by field, level and place. Click a bar to filter the whole page." />
      <Load q={q}>{(d) => {
        const n = d.totals, whole = all.data?.totals, part = (x: number) => `${pct(x / Math.max(n.ads, 1), 1)} of ads`;
        return (
          <>
            <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
              <Tile icon={Briefcase} label="Unique real ads" value={full(n.ads)} note={f.status === "open" ? "confirmed open" : `${full(n.confirmed_open)} confirmed open`} compare={whole && n.ads !== whole.ads ? { text: `${pct(n.ads / Math.max(whole.ads, 1), 1)} of all ${full(whole.ads)} ads`, ratio: n.ads / Math.max(whole.ads, 1) } : undefined} />
              <Tile icon={Building2} label="Employers" value={full(n.employers)} note={`in ${n.countries} ${n.countries === 1 ? "country" : "countries"}`} compare={whole && n.employers !== whole.employers ? { text: `${pct(n.employers / Math.max(whole.employers, 1), 1)} of all ${full(whole.employers)}`, ratio: n.employers / Math.max(whole.employers, 1) } : undefined} />
              {([[Home, "Say remote", "says_remote"], [MapPin, "Say hybrid", "says_hybrid"], [Sprout, "Beginner titles", "beginner"], [Wallet, "State pay", "with_pay"]] as const).map(([I, label, k]) => (
                <Tile key={k} icon={I} label={label} value={full(n[k])} note={part(n[k])} compare={whole && n.ads !== whole.ads ? { text: `${pct(whole[k] / Math.max(whole.ads, 1), 1)} across all ads`, ratio: whole[k] / Math.max(whole.ads, 1) } : undefined} />))}
            </div>
            <div className="mb-5 grid items-start gap-5 lg:grid-cols-3">
              <Panel className="lg:col-span-2" title="Where the ads sit by field" note="Area = number of ads. Click a field to filter the whole page." columns={[{ key: "name", label: "Field" }, ADS]} rows={d.fields}><Treemap label="Treemap of ads by job field" items={d.fields.filter((x) => x.name !== "Not classified").map((x) => ({ name: x.name, value: x.ads }))} height={300} onPick={(name) => f.set({ field: name })} /></Panel>
              <Panel title="Level mix" note="Only when the title says it" columns={[{ key: "name", label: "Level" }, ADS]} rows={d.levels}><Donut label="Share of ads by level" items={d.levels.filter((x) => x.name !== "Not stated").map((x) => ({ name: x.name, value: x.ads }))} height={300} /></Panel>
            </div>
            <Load q={fl}>{(g) => { const top = new Set(Object.entries(g.field_to_level.filter((l) => l.target !== "Not stated").reduce<Record<string, number>>((a, l) => ({ ...a, [l.source]: (a[l.source] ?? 0) + l.ads }), {})).sort((a, b) => b[1] - a[1]).slice(0, 10).map(([k]) => k)); return g.field_to_level.length === 0 ? null : (
              <Panel className="mb-5" title="From field to level to work mode" note="Each band is a number of ads. The ten fields with most titles that state a level are shown. The first column is the job field, then the level, then what the title says about remote or hybrid work." columns={[{ key: "source", label: "From" }, { key: "target", label: "To" }, { key: "ads", label: "Ads", right: true, format: full }]} rows={[...g.field_to_level, ...g.level_to_mode]}>
                <Sankey label="Flow of ads from job field to level to work mode" height={460} links={[...g.field_to_level.filter((l) => l.source !== "Not classified" && l.target !== "Not stated" && top.has(l.source)), ...g.level_to_mode.filter((l) => l.source !== "Not stated" && l.target !== "Not stated")]} />
              </Panel>); }}</Load>
            <div className="grid items-start gap-5 lg:grid-cols-2">
              <Panel title="Job fields" note="Read from the job title" columns={[{ key: "name", label: "Field" }, ADS]} rows={d.fields}><Bars items={d.fields.map((x) => ({ name: x.name, value: x.ads }))} format={full} onPick={(field) => f.set({ field: f.field === field ? undefined : field })} /></Panel>
              <div className="grid min-w-0 content-start gap-5">
                <Panel title="Countries" note="Follows where we could collect, not where most jobs are" columns={[{ key: "name", label: "Country" }, ADS]} rows={d.countries}><Bars items={d.countries.map((x) => ({ name: x.name, value: x.ads }))} format={full} onPick={(country) => f.set({ country: f.country === country ? undefined : country })} /></Panel>
                <Panel title="Level" note="Only when the title says it" columns={[{ key: "name", label: "Level" }, ADS]} rows={d.levels}><Bars items={d.levels.map((x) => ({ name: x.name, value: x.ads }))} format={full} /></Panel>
              </div>
              <Panel title="Skills" note="Share of ads that name at least one skill" columns={[{ key: "skill", label: "Skill" }, ADS, { key: "share", label: "Share", right: true, format: (v: number) => pct(v, 1) }]} rows={d.skills}><Bars items={d.skills.map((x) => ({ name: x.skill, value: x.share, hint: `${full(x.ads)} ads` }))} format={(v) => pct(v, 1)} /></Panel>
              <Panel title="Employers with most ads" columns={[{ key: "name", label: "Employer" }, ADS]} rows={d.employers}><Bars items={d.employers.map((x) => ({ name: x.name, value: x.ads }))} format={full} /></Panel>
            </div>
            <div className="mt-5"><Load q={t}>{(m) => (
              <Panel title="When the ads were posted" note={`Last 24 months, all statuses. ${full(m.without_date)} ads have no date.`} columns={[{ key: "month", label: "Month", format: month }, ...SERIES.map(([key, label]) => ({ key, label, right: true, format: full }))]} rows={m.months}>
                <Warning>{m.notes[0]}</Warning><div className="mt-3"><Posted data={m} /></div>
              </Panel>)}</Load></div>
            <Notes items={[...d.notes, ...(d.loaded_at ? [`Data last loaded ${new Date(d.loaded_at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}.`] : [])]} />
          </>
        );
      }}</Load>
    </>
  );
}
