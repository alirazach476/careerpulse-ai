"use client";
import { Network } from "@/components/charts";
import { Heading } from "@/components/shell";
import { Bars, Load, Notes, Panel, Tile } from "@/components/ui";
import { useSearchParams } from "next/navigation";
import { full, pct, type Skills, useApi, useFilters } from "@/lib/api";

function Grid({ data }: { data: Skills["by_field"] }) {
  const fields = [...new Set(data.map((d) => d.job_field))].sort(), total = new Map<string, number>();
  for (const d of data) total.set(d.skill, (total.get(d.skill) ?? 0) + d.share);
  const skills = [...total].sort((a, b) => b[1] - a[1]).map(([s]) => s), at = new Map(data.map((d) => [`${d.job_field}|${d.skill}`, d.share]));
  const top = Math.max(...data.map((d) => d.share));
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[900px] border-separate border-spacing-0.5 text-xs">
        <thead><tr><td /><>{skills.map((s) => <th key={s} scope="col" className="h-28 align-bottom font-normal text-soft"><span className="inline-block rotate-180 [writing-mode:vertical-rl]">{s}</span></th>)}</></tr></thead>
        <tbody>{fields.map((f) => (
          <tr key={f}><th scope="row" className="pr-3 text-left font-normal whitespace-nowrap">{f}</th>
            {skills.map((s) => { const v = at.get(`${f}|${s}`) ?? 0, k = Math.round((v / top) * 100); return <td key={s} title={`${f}, ${s}: ${pct(v, 1)} of ads`} className="num h-7 rounded text-center" style={{ background: `color-mix(in oklab, var(--s1) ${Math.round(k * 0.6)}%, var(--map-0))`, color: "var(--ink)" }}>{pct(v)}</td>; })}
          </tr>))}
        </tbody>
      </table>
    </div>
  );
}

const LEVELS: [string, string][] = [["", "Any level"], ["required", "Required"], ["preferred", "Preferred"], ["mentioned", "Only mentioned"]];

export default function Page() {
  const f = useFilters(), level = useSearchParams().get("level") ?? "", q = useApi<Skills>("analytics/skills", { ...f.params, level: level || undefined }), share = { key: "share", label: "Share", right: true, format: (v: number) => pct(v, 1) };
  return (
    <>
      <Heading title="Skills" text="Skills read from the text employers wrote in their ads. Skills suggested by AI are not counted here." />
      <select aria-label="Skill level" className="-mt-2 mb-5 h-9 rounded-lg border border-line bg-card px-2.5 text-[13px] text-ink" value={level} onChange={(e) => f.set({ level: e.target.value })}>
        {LEVELS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select>
      <Load q={q}>{(d) => (
        <>
          <div className="mb-5 grid max-w-xl grid-cols-2 gap-3"><Tile label="Ads whose text we read" value={full(d.ads_read)} /><Tile label="Ads with at least one skill" value={full(d.ads_with_skills)} /></div>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <Panel title="Most named skills" note="Share of ads whose text we read" columns={[{ key: "skill", label: "Skill" }, { key: "category", label: "Kind" }, { key: "required_share", label: "Required", right: true, format: (v: number | null) => (v == null ? "" : pct(v)) }, { key: "ads", label: "Ads", right: true, format: full }, share]} rows={d.skills}><Bars items={d.skills.slice(0, 25).map((s) => ({ name: s.skill, value: s.share, hint: `${full(s.ads)} ads` }))} format={(v) => pct(v, 1)} /></Panel>
            <Panel title="Skills named together" note="Number of ads that name both, in all countries and job fields you chose, closed ads included" columns={[{ key: "skill_a", label: "Skill" }, { key: "skill_b", label: "With" }, { key: "together", label: "Ads", right: true, format: full }, { key: "lift", label: "Times chance", right: true, format: (v: number | null) => (v == null ? "" : v.toFixed(1)) }]} rows={d.pairs}><Bars items={d.pairs.map((p) => ({ name: `${p.skill_a} + ${p.skill_b}`, value: p.together, hint: p.lift == null ? undefined : `${p.lift.toFixed(1)} times more often than chance` }))} format={full} /></Panel>
          </div>
          <Panel className="mt-5" title="How skills connect" note="Each dot is a skill, each line means ads name both. Bigger dot = more ads. Drag a dot or scroll to zoom." columns={[{ key: "skill_a", label: "Skill" }, { key: "skill_b", label: "With" }, { key: "together", label: "Ads naming both", right: true, format: full }]} rows={d.pairs}>
            <Network label="Network of skills named together" height={420} nodes={(() => { const own = new Map(d.skills.map((x) => [x.skill, x.ads])), seen = new Map<string, number>(); d.pairs.forEach((p) => [p.skill_a, p.skill_b].forEach((n) => seen.set(n, own.get(n) ?? Math.max(seen.get(n) ?? 0, p.together)))); return [...seen].map(([name, value]) => ({ name, value, group: Math.max(0, ["Soft skill", "Technical skill", "Tool"].indexOf(d.skills.find((x) => x.skill === name)?.category ?? "")) })); })()} links={d.pairs.map((p) => ({ a: p.skill_a, b: p.skill_b, together: p.together }))} />
          </Panel>
          <Panel className="mt-5" title="Skills by job field" note="Share of each field's ads that name the skill; stronger colour means more" columns={[{ key: "job_field", label: "Field" }, { key: "skill", label: "Skill" }, share]} rows={d.by_field}><Grid data={d.by_field} /></Panel>
          <Notes items={d.notes} />
        </>)}</Load>
    </>
  );
}
