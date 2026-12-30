"use client";
import { ArrowLeft, Briefcase, Layers, Target, Wallet } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo } from "react";
import { Network } from "@/components/charts";
import { Heading } from "@/components/shell";
import { Bars, Load, Logo, Notes, Panel, Tile } from "@/components/ui";
import { full, pct, short } from "@/lib/api";
import { btn, btn2, useGet, useMe } from "@/lib/app";

type Skill = { skill: string; category: string; ads: number; share: number; required_share: number; lift: number | null };
type Road = { kind: string; name: string; label: string; ads: number; ads_with_skills: number; stages: Record<"foundation" | "core" | "specialist", Skill[]>; pairs: { a: string; b: string; together: number }[];
  levels: Record<string, number>; countries: Record<string, number>; employers: Record<string, number>; pay: { currency: string; ads: number; q1: number; median: number; q3: number } | null; notes: string[] };
const STAGES = [["foundation", "1. Foundation", "Named by a large share of the ads. Most employers expect these."], ["core", "2. Core", "Named by a fair share. They separate a ready candidate from a beginner."], ["specialist", "3. Specialist", "Less common overall but much more common here than across all fields. They mark a specialty."]] as const;
const title = (s: string) => (s === s.toLowerCase() ? s.replace(/\b\p{L}/gu, (m) => m.toUpperCase()) : s);
const items = (o: Record<string, number>) => Object.entries(o).map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value);

export default function Page() {
  const { kind, name } = useParams<{ kind: string; name: string }>(), me = useMe(), q = useGet<Road>(`roadmaps/${kind}/${encodeURIComponent(decodeURIComponent(name))}`);
  return (
    <>
      <Link href="/roadmaps" className="mb-3 inline-flex items-center gap-1 text-[13px] text-accent"><ArrowLeft size={14} aria-hidden />All roadmaps</Link>
      <Load q={{ ...q, isPlaceholderData: false, error: q.error ?? null }}>{(d) => <Body d={d} signed={!!me.data?.signed_in} />}</Load>
    </>
  );
}

function Body({ d, signed }: { d: Road; signed: boolean }) {
  const all = Object.values(d.stages).flat();
  const nodes = useMemo(() => { const seen = new Map<string, { name: string; value: number; group: number }>(); (["foundation", "core", "specialist"] as const).forEach((st, g) => d.stages[st].forEach((s) => seen.set(s.skill, { name: s.skill, value: s.ads, group: g }))); return [...seen.values()]; }, [d]);
  const linked = useMemo(() => new Set(d.pairs.flatMap((p) => [p.a, p.b])), [d]);
  const search = d.kind === "role" ? `q=${encodeURIComponent(d.label)}` : `job_field=${encodeURIComponent(d.name)}`;
  return (
    <>
      <div className="mb-5 flex flex-wrap items-center gap-4"><Logo name={d.label} size={52} /><div className="min-w-0 flex-1"><Heading title={title(d.label)} text={`${d.kind === "field" ? "Job field" : "Role"} roadmap, from ${full(d.ads_with_skills)} unique ads that name at least one skill.`} filters={false} /></div>
        <span className="flex gap-2"><Link href={`/jobs?${search}`} className={btn}><Briefcase size={14} aria-hidden />See these jobs</Link>{signed && <Link href="/roadmap" className={btn2}>Check my own gap</Link>}</span></div>
      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Tile icon={Layers} label="Ads in this path" value={full(d.ads)} note={`${pct(d.ads_with_skills / Math.max(d.ads, 1), 0)} name at least one skill`} />
        <Tile icon={Target} label="Skills in the roadmap" value={String(all.length)} note={`${d.stages.foundation.length} foundation, ${d.stages.core.length} core, ${d.stages.specialist.length} specialist`} />
        <Tile icon={Wallet} label="Median stated yearly pay" value={d.pay ? `${full(Math.round(d.pay.median))} ${d.pay.currency}` : "not enough ads"} note={d.pay ? `middle half ${short(d.pay.q1)} to ${short(d.pay.q3)}, ${full(d.pay.ads)} ads` : "fewer than 30 ads state a yearly amount"} />
        <Tile label="Most common level" value={items(d.levels).filter((l) => l.name !== "Not stated")[0]?.name ?? "not stated"} note="read from the title; many titles state none" />
      </div>
      <ol className="space-y-4" aria-label="Roadmap stages">
        {STAGES.map(([k, t, text]) => (
          <li key={k} className="card rise p-5"><div className="flex flex-wrap items-baseline justify-between gap-2"><h2 className="font-semibold">{t}</h2><p className="text-[13px] text-soft">{text}</p></div>
            {d.stages[k].length === 0 ? <p className="mt-3 text-[13px] text-soft">No skill reaches this band for this path.</p> :
              <ul className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{d.stages[k].map((s) => (
                <li key={s.skill} className="rounded-lg border border-line p-3" title={`${s.skill}: named in ${full(s.ads)} ads${s.lift ? `, ${s.lift.toFixed(1)} times as common as across all fields` : ""}`}>
                  <div className="flex items-center justify-between gap-2"><span className="font-medium">{s.skill}</span><span className="num text-xs text-soft">{pct(s.share, 0)}</span></div>
                  <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-hover" aria-hidden><div className="h-full rounded-full bg-s1" style={{ width: `${Math.min(100, s.share * 100)}%` }} /></div>
                  <p className="mt-1.5 text-xs text-soft">{s.category} · {pct(s.required_share, 0)} as required{s.lift && s.lift >= 1.5 ? ` · ${s.lift.toFixed(1)}× more common than overall` : ""}</p></li>))}</ul>}
          </li>))}
      </ol>
      <div className="mt-5 grid items-start gap-5 lg:grid-cols-2">
        <Panel title="Skills named together" note="Bigger dot = more ads name the skill, thicker line = more ads name both. Drag a dot; scroll to zoom." columns={[{ key: "a", label: "Skill" }, { key: "b", label: "With" }, { key: "together", label: "Ads naming both", right: true, format: full }]} rows={d.pairs}>
          <Network label={`Skills named together in ${d.label} ads`} nodes={nodes.filter((n) => linked.has(n.name))} links={d.pairs} height={380} /></Panel>
        <div className="grid min-w-0 content-start gap-5">
          <Panel title="Levels" note="Only when the title says it" columns={[{ key: "name", label: "Level" }, { key: "value", label: "Ads", right: true, format: full }]} rows={items(d.levels)}><Bars items={items(d.levels)} format={full} /></Panel>
          <Panel title="Where the ads are" columns={[{ key: "name", label: "Country" }, { key: "value", label: "Ads", right: true, format: full }]} rows={items(d.countries)}><Bars items={items(d.countries)} format={full} /></Panel>
          <Panel title="Employers with most ads" columns={[{ key: "name", label: "Employer" }, { key: "value", label: "Ads", right: true, format: full }]} rows={items(d.employers)}><Bars items={items(d.employers)} format={full} /></Panel>
        </div>
      </div>
      <Notes items={d.notes} />
    </>
  );
}
