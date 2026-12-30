"use client";
import { Heading } from "@/components/shell";
import { type Column, Load, Notes, Panel, Tile } from "@/components/ui";
import { type Dataset, full, pct, useApi } from "@/lib/api";

const PARTS = [["has_place", "Place"], ["has_posted_date", "Date"], ["has_employment_type", "Job type"], ["has_pay", "Pay"], ["has_link", "Link"], ["text_from_ad", "Text from the ad"]] as const;

export default function Page() {
  const q = useApi<{ datasets: Dataset[]; notes: string[] }>("analytics/data-quality"), n = { right: true, format: full };
  const columns: Column[] = [{ key: "dataset", label: "Dataset" }, { key: "real_ads_unique", label: "Unique real ads", ...n }, { key: "ai_profiles", label: "AI-written profiles", ...n }, { key: "rejected", label: "Rejected", ...n }, ...PARTS.map(([key, label]) => ({ key, label, right: true, format: (v: number) => pct(v) }))];
  return (
    <>
      <Heading title="Data quality" filters={false} text="What each dataset holds and how complete it is. This is the only page that shows AI-written profiles." />
      <Load q={q}>{(d) => {
        const sum = (k: "real_ads_unique" | "ai_profiles" | "real_ads_with_ai_text" | "rows_total") => d.datasets.reduce((a, x) => a + x[k], 0), real = d.datasets.filter((x) => x.real_rows > 0);
        return (
          <>
            <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-4"><Tile label="Rows stored" value={full(sum("rows_total"))} note={`${d.datasets.length} datasets`} /><Tile label="Unique real ads" value={full(sum("real_ads_unique"))} /><Tile label="AI-written profiles" value={full(sum("ai_profiles"))} note="labelled, never counted as jobs" /><Tile label="Real ads with AI text" value={full(sum("real_ads_with_ai_text"))} note="real job, AI description" /></div>
            <Panel title="Completeness" note="Share of real ads that have each field; stronger colour means more" columns={columns} rows={d.datasets}>
              <div className="overflow-x-auto"><table className="w-full min-w-[720px] border-separate border-spacing-0.5 text-[13px]">
                <thead className="text-soft"><tr><th scope="col" className="text-left font-medium">Dataset</th><th scope="col" className="pr-3 text-right font-medium">Real ads</th>{PARTS.map(([k, l]) => <th key={k} scope="col" className="font-medium">{l}</th>)}</tr></thead>
                <tbody>{real.map((x) => <tr key={x.dataset}><th scope="row" className="text-left font-normal">{x.dataset}</th><td className="num pr-3 text-right text-soft">{full(x.real_ads_unique)}</td>
                  {PARTS.map(([k, l]) => { const v = x[k] ?? 0; return <td key={k} title={`${x.dataset}, ${l}: ${pct(v)}`} className="num h-7 rounded text-center text-xs" style={{ background: `color-mix(in oklab, var(--s1) ${Math.round(v * 60)}%, var(--map-0))`, color: "var(--ink)" }}>{pct(v)}</td>; })}</tr>)}</tbody>
              </table></div>
            </Panel>
            <Notes items={d.notes} />
          </>
        );
      }}</Load>
    </>
  );
}
