"use client";
import type { FeatureCollection } from "geojson";
import { useCallback } from "react";
import { feature } from "topojson-client";
import world from "world-atlas/countries-110m.json";
import { Chart, type Colors, echarts, esc, tip } from "@/components/chart";
import { Heading } from "@/components/shell";
import { Bars, Load, Notes, Panel } from "@/components/ui";
import { full, type Locations, useApi, useFilters } from "@/lib/api";

const NAMES: Record<string, string> = { "United States of America": "United States", "Dominican Rep.": "Dominican Republic", "Bosnia and Herz.": "Bosnia and Herzegovina", Macedonia: "North Macedonia", "Dem. Rep. Congo": "DR Congo" };
const topo = world as unknown as Parameters<typeof feature>[0];
const shapes = feature(topo, topo.objects.countries) as unknown as FeatureCollection;
for (const s of shapes.features) s.properties = { name: NAMES[s.properties?.name] ?? s.properties?.name };
shapes.features = shapes.features.filter((s) => s.properties?.name !== "Antarctica");
// shapes that cross the date line (Russia, Fiji) are drawn past 180 degrees instead of as stripes across the map
const fix = (ring: number[][]) => { const x = ring.map((p) => p[0]); return Math.max(...x) - Math.min(...x) > 180 ? ring.map(([a, b]) => [a < 0 ? a + 360 : a, b]) : ring; };
for (const { geometry: g } of shapes.features) {
  if (g.type === "Polygon") g.coordinates = g.coordinates.map(fix);
  if (g.type === "MultiPolygon") g.coordinates = g.coordinates.map((p) => p.map(fix));
}
echarts.registerMap("world", shapes as never);
const ON_MAP = new Set(shapes.features.map((s) => s.properties?.name));
const STEPS = [[1, 999], [1000, 9999], [10000, 49999], [50000, undefined]] as const;

function World({ d, onPick }: { d: Locations; onPick: (n: string) => void }) {
  const option = useCallback((c: Colors) => {
    const by = new Map(d.countries.map((x) => [x.name, x]));
    return {
      tooltip: { trigger: "item" as const, ...tip(c), formatter: (p: unknown) => { const n = (p as { name: string }).name, x = by.get(n); return x ? `<b>${full(x.ads)} ads</b><br>${esc(n)}, ${full(x.employers)} employers` : `${esc(n)}: no ads`; } },
      visualMap: { type: "piecewise" as const, left: 0, bottom: 0, itemWidth: 12, itemHeight: 12, textStyle: { color: c.soft }, pieces: STEPS.map(([a, b], i) => ({ gte: a, ...(b ? { lte: b } : {}), label: b ? `${full(a)} to ${full(b)}` : `${full(a)} or more`, color: [c.map1, c.map2, c.map3, c.map4][i] })) },
      series: [{ type: "map" as const, map: "world", roam: false, top: 0, bottom: 0, left: 0, right: 0, selectedMode: false as const, data: d.countries.map((x) => ({ name: x.name, value: x.ads })), itemStyle: { areaColor: c.map0, borderColor: c.card, borderWidth: 0.7 }, label: { show: false }, emphasis: { label: { show: false }, itemStyle: { areaColor: c.s2 } } }],
    };
  }, [d]);
  return <Chart label="World map of ads by country" height={430} option={option} onPick={(n) => d.countries.some((x) => x.name === n) && onPick(n)} />;
}

export default function Page() {
  const f = useFilters(), q = useApi<Locations>("analytics/locations", f.params), pick = (country: string) => f.set({ country: f.country === country ? undefined : country });
  const ads = { key: "ads", label: "Ads", right: true, format: full };
  return (
    <>
      <Heading title="Places" text="Where the ads we hold are. The map follows where we could collect with permission, not where most jobs are." />
      <Load q={q}>{(d) => {
        const off = d.countries.filter((c) => !ON_MAP.has(c.name));
        return (
          <>
            <Panel title="Ads by country" note="Click a country to filter" columns={[{ key: "name", label: "Country" }, ads, { key: "employers", label: "Employers", right: true, format: full }]} rows={d.countries}>
              <World d={d} onPick={pick} />
              {off.length > 0 && <p className="mt-3 text-[13px] text-soft">Too small for the map: {off.slice(0, 8).map((c) => `${c.name} ${full(c.ads)}`).join(", ")}{off.length > 8 && `, and ${off.length - 8} more in the table`}.</p>}
            </Panel>
            <div className="mt-5 grid gap-5 lg:grid-cols-2">
              <Panel title="Countries" columns={[{ key: "name", label: "Country" }, ads]} rows={d.countries}><Bars items={d.countries.slice(0, 20).map((c) => ({ name: c.name, value: c.ads, hint: `${full(c.employers)} employers` }))} format={full} onPick={pick} /></Panel>
              <Panel title="Cities" columns={[{ key: "city", label: "City" }, { key: "country", label: "Country" }, ads]} rows={d.cities}><Bars items={d.cities.slice(0, 20).map((c) => ({ name: `${c.city}, ${c.country}`, value: c.ads }))} format={full} /></Panel>
            </div>
            <Notes items={[...d.notes, "Map outlines come from Natural Earth and take no position on borders."]} />
          </>
        );
      }}</Load>
    </>
  );
}
