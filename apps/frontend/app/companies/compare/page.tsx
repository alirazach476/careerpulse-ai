"use client";
import { Plus, X } from "lucide-react";
import { useState } from "react";
import { useQueries } from "@tanstack/react-query";
import { RadarCompare } from "@/components/charts";
import { Heading } from "@/components/shell";
import { Empty, Logo, Notes, Panel, Skeleton } from "@/components/ui";
import { full, pct } from "@/lib/api";
import { call, Field, input, useGet } from "@/lib/app";

type C = { name: string; totals: { active: number; closed: number; with_pay: number }; by_country: { name: string; ads: number }[]; by_job_field: { name: string; ads: number }[]; work_mode: { name: string; ads: number }[]; levels: { name: string; ads: number }[];
  top_skills: { skill: string; ads: number }[]; notes: string[] };
type L = { items: { employer_key: number; employer: string; ads: number }[] };
const sum = (x: { ads: number }[]) => x.reduce((a, b) => a + b.ads, 0);
const share = (x: { name: string; ads: number }[], ...names: string[]) => sum(x.filter((i) => names.includes(i.name))) / Math.max(sum(x), 1);

export default function Page() {
  const [chosen, setChosen] = useState<{ id: number; name: string }[]>([]), [s, setS] = useState("");
  const found = useGet<L>(s.length > 1 ? `companies?page_size=6&search=${encodeURIComponent(s)}` : null);
  const res = useQueries({ queries: chosen.map((c) => ({ queryKey: ["g", `companies/${c.id}`], queryFn: () => call<C>("GET", `companies/${c.id}`), staleTime: 30_000 })) });
  const ready = res.every((r) => r.data) && chosen.length >= 2, data = res.map((r) => r.data).filter((x): x is C => !!x);
  const measures: [string, (d: C) => number, (d: C) => string][] = [
    ["Open ads", (d) => d.totals.active, (d) => full(d.totals.active)], ["Countries", (d) => d.by_country.length, (d) => String(d.by_country.length)], ["Job fields", (d) => d.by_job_field.length, (d) => String(d.by_job_field.length)],
    ["Share stating pay", (d) => d.totals.with_pay / Math.max(d.totals.active, 1), (d) => pct(d.totals.with_pay / Math.max(d.totals.active, 1), 1)],
    ["Share saying remote", (d) => share(d.work_mode, "Remote"), (d) => pct(share(d.work_mode, "Remote"), 1)], ["Share of beginner titles", (d) => share(d.levels, "Intern or trainee", "Entry level"), (d) => pct(share(d.levels, "Intern or trainee", "Entry level"), 1)],
  ];
  const skills = [...new Set(data.flatMap((d) => d.top_skills.slice(0, 8).map((x) => x.skill)))];
  return (
    <>
      <Heading title="Compare companies" text="Choose two to four employers. Every number comes from the ads we hold for them; ad counts follow our collection, not company size." filters={false} />
      <div className="card mb-5 p-4">
        <div className="flex flex-wrap gap-2" aria-label="Chosen companies">{chosen.map((c) => <span key={c.id} className="inline-flex items-center gap-2 rounded-full border border-line bg-hover py-1 pl-1.5 pr-2 text-[13px]"><Logo name={c.name} size={22} />{c.name}<button type="button" aria-label={`Remove ${c.name}`} onClick={() => setChosen(chosen.filter((x) => x.id !== c.id))} className="rounded-full p-0.5 hover:bg-line"><X size={13} /></button></span>)}
          {chosen.length === 0 && <span className="text-[13px] text-soft">No company chosen yet.</span>}</div>
        {chosen.length < 4 && <div className="mt-3 max-w-md"><Field label="Add a company" hint="Type at least two letters"><input className={input} value={s} maxLength={80} onChange={(e) => setS(e.target.value)} /></Field>
          {found.data && <ul className="mt-2 divide-y divide-line rounded-lg border border-line">{found.data.items.filter((x) => !chosen.some((c) => c.id === x.employer_key)).map((x) => <li key={x.employer_key}><button type="button" onClick={() => { setChosen([...chosen, { id: x.employer_key, name: x.employer }]); setS(""); }} className="flex w-full items-center gap-2 px-3 py-2 text-left text-[13px] hover:bg-hover"><Plus size={13} aria-hidden /><span className="flex-1 truncate">{x.employer}</span><span className="num text-soft">{full(x.ads)} ads</span></button></li>)}</ul>}</div>}
      </div>
      {chosen.length < 2 ? <div className="card"><Empty icon={Plus} title="Choose at least two companies" text="Search for a name above and add it. The comparison appears here." /></div>
        : !ready ? <div className="grid gap-5 lg:grid-cols-2"><div className="card p-5"><Skeleton className="h-72" /></div><div className="card p-5"><Skeleton className="h-72" /></div></div> : (
          <>
            <div className="grid items-start gap-5 lg:grid-cols-2">
              <Panel title="Profile" note="Each axis is scaled so the highest of the chosen companies reaches the edge. Hover for the real numbers." columns={[{ key: "m", label: "Measure" }, ...data.map((d, i) => ({ key: `c${i}`, label: d.name, right: true }))]}
                rows={measures.map(([m, , t]) => ({ m, ...Object.fromEntries(data.map((d, i) => [`c${i}`, t(d)])) }))}>
                <RadarCompare label="Companies compared on six measures" axes={measures.map((m) => m[0])} series={data.map((d) => ({ name: d.name, raw: measures.map((m) => m[2](d)), values: measures.map(([, f]) => { const top = Math.max(...data.map(f), 1e-9); return Math.round((f(d) / top) * 100); }) }))} /></Panel>
              <Panel title="Skills their ads name" note="Ads naming each skill, for the eight most named by each company" columns={[{ key: "skill", label: "Skill" }, ...data.map((d, i) => ({ key: `c${i}`, label: d.name, right: true, format: (v: number | null) => (v == null ? "–" : full(v)) }))]}
                rows={skills.map((sk) => ({ skill: sk, ...Object.fromEntries(data.map((d, i) => [`c${i}`, d.top_skills.find((x) => x.skill === sk)?.ads ?? null])) }))}>
                <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Skills table, scrollable"><table className="w-full text-[13px]"><thead><tr className="text-left text-soft"><th className="py-1 pr-3 font-medium">Skill</th>{data.map((d) => <th key={d.name} className="py-1 pr-3 text-right font-medium">{d.name}</th>)}</tr></thead>
                  <tbody>{skills.map((sk) => { const row = data.map((d) => d.top_skills.find((x) => x.skill === sk)?.ads ?? 0), top = Math.max(...row, 1); return <tr key={sk} className="border-t border-line/60"><td className="py-1.5 pr-3">{sk}</td>{row.map((v, i) => <td key={i} className="num py-1.5 pr-3 text-right" style={{ background: v ? `color-mix(in srgb, var(--s1) ${Math.round((v / top) * 40)}%, transparent)` : undefined }}>{v ? full(v) : "–"}</td>)}</tr>; })}</tbody></table></div></Panel>
            </div>
            <Notes items={["Ads naming a skill are counts, so a company with more ads shows more of everything. Use the shares (pay, remote, beginner) to compare fairly.", ...data[0].notes.slice(0, 1)]} />
          </>)}
    </>
  );
}
