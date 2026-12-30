"use client";
import { ArrowRight, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Network, RoleMap } from "@/components/charts";
import { Heading } from "@/components/shell";
import { Bars, Empty, Load, Logo, Notes, Panel, Tile } from "@/components/ui";
import { full, pct, short } from "@/lib/api";
import { Field, input, Pill, useGet } from "@/lib/app";

type Roles = { items: { key: string; label: string; ads: number }[] };
type Neighbour = { key: string; label: string; ads: number; pay: { median: number; currency: string; ads: number } | null; similarity: number; shared: { skill: string; mine: number; theirs: number }[]; to_add: { skill: string; share: number }[]; already_shared: { skill: string; share: number }[] };
type Role = { role: string; key: string; ads: number; pay: { median: number; currency: string } | null; neighbours: Neighbour[]; notes: string[] };
type Skill = { skill: string; category: string; cluster_label: string; cluster_size: number; related: { name: string; category: string; together: number; lift: number; npmi: number }[]; notes: string[] };
type MapData = { nodes: { key: string; label: string; ads: number; field: string }[]; links: { a: string; b: string; similarity: number }[]; notes: string[] };
type SkillList = { items: { name: string; category: string; cluster_label: string }[] };
const TABS = [["moves", "Role to role"], ["skills", "Skill links"], ["map", "Role map"]] as const;

function Moves() {
  const [s, setS] = useState(""), [key, setKey] = useState("data engineer"), list = useGet<Roles>(`graph/roles${s.length > 1 ? `?search=${encodeURIComponent(s)}` : ""}`), q = useGet<Role>(`graph/roles/${encodeURIComponent(key)}`);
  return (
    <>
      <div className="mb-4 grid max-w-3xl gap-3 sm:grid-cols-[1fr_1fr]">
        <Field label="Find a role"><input className={input} value={s} maxLength={60} onChange={(e) => setS(e.target.value)} placeholder="for example nurse, analyst, engineer" /></Field>
        <Field label="Starting role"><select className={input} value={key} onChange={(e) => setKey(e.target.value)}>{!list.data?.items.some((r) => r.key === key) && <option value={key}>{key}</option>}{list.data?.items.map((r) => <option key={r.key} value={r.key}>{r.label} ({full(r.ads)} ads)</option>)}</select></Field>
      </div>
      <Load q={q}>{(d) => (
        <>
          <div className="mb-5 flex items-center gap-3"><Logo name={d.role} size={44} /><div><h2 className="text-lg font-semibold">Roles close to {d.role}</h2><p className="text-[13px] text-soft">{full(d.ads)} ads name skills{d.pay ? ` · median stated pay ${short(d.pay.median)} ${d.pay.currency}` : ""}</p></div></div>
          <ul className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">{d.neighbours.map((n) => (
            <li key={n.key} className="card rise p-4">
              <div className="flex items-start justify-between gap-2"><div className="flex min-w-0 items-center gap-2.5"><Logo name={n.label} size={34} /><div className="min-w-0"><h3 className="truncate font-semibold">{n.label}</h3><p className="text-xs text-soft">{full(n.ads)} ads{n.pay ? ` · ${short(n.pay.median)} ${n.pay.currency}` : ""}</p></div></div>
                <Pill>{pct(n.similarity, 0)} alike</Pill></div>
              <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-hover" aria-hidden><div className="h-full rounded-full bg-s1" style={{ width: `${n.similarity * 100}%` }} /></div>
              {n.already_shared.length > 0 && <div className="mt-3"><p className="text-xs font-medium text-soft">Skills both roles ask for</p><ul className="mt-1 flex flex-wrap gap-1">{n.already_shared.slice(0, 6).map((x) => <li key={x.skill} className="rounded-full border border-line px-2 py-0.5 text-xs">{x.skill}</li>)}</ul></div>}
              {n.to_add.length > 0 ? <div className="mt-3"><p className="flex items-center gap-1 text-xs font-medium text-soft"><Plus size={12} aria-hidden />Skills this role asks for that {d.role} ads rarely do</p><ul className="mt-1 flex flex-wrap gap-1">{n.to_add.slice(0, 6).map((x) => <li key={x.skill} title={`named in ${pct(x.share, 0)} of its ads`} className="rounded-full bg-wash px-2 py-0.5 text-xs text-accent">{x.skill}</li>)}</ul></div> : <p className="mt-3 text-xs text-soft">No clear skill gap: the two profiles are almost the same.</p>}
              <button type="button" onClick={() => setKey(n.key)} className="mt-3 inline-flex items-center gap-1 text-[13px] text-accent">Explore from here <ArrowRight size={13} aria-hidden /></button>
              <Link href={`/roadmaps/role/${encodeURIComponent(n.key)}`} className="ml-4 text-[13px] text-accent underline-offset-2 hover:underline">Roadmap</Link>
            </li>))}</ul>
          <Notes items={d.notes} />
        </>)}</Load>
    </>
  );
}

function Links() {
  const all = useGet<SkillList>("graph/skills"), [name, setName] = useState("Python"), q = useGet<Skill>(`graph/skills/${encodeURIComponent(name)}`);
  return (
    <>
      <div className="mb-4 max-w-sm"><Field label="Skill"><select className={input} value={name} onChange={(e) => setName(e.target.value)}>{all.data?.items.map((x) => <option key={x.name}>{x.name}</option>)}</select></Field></div>
      <Load q={q}>{(d) => (
        <>
          <div className="mb-5 grid gap-3 sm:grid-cols-3"><Tile label="Skill" value={d.skill} note={d.category} /><Tile label="Skill family" value={d.cluster_label} note={`${d.cluster_size} skills that cluster together`} /><Tile label="Strongest link" value={d.related[0]?.name ?? "none"} note={d.related[0] ? `${full(d.related[0].together)} ads name both` : undefined} /></div>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <Panel title={`Skills linked with ${d.skill}`} note="Drag a dot, scroll to zoom. Line width is link strength." columns={[{ key: "name", label: "Skill" }, { key: "together", label: "Ads naming both", right: true, format: full }, { key: "lift", label: "Times chance", right: true, format: (v: number) => v.toFixed(1) }, { key: "npmi", label: "Strength", right: true, format: (v: number) => v.toFixed(2) }]} rows={d.related}>
              <Network label={`Skills linked with ${d.skill}`} height={420} nodes={[{ name: d.skill, value: Math.max(...d.related.map((r) => r.together)) * 1.3, group: 0 }, ...d.related.map((r) => ({ name: r.name, value: r.together, group: 1 }))]} links={d.related.map((r) => ({ a: d.skill, b: r.name, together: r.together }))} /></Panel>
            <Panel title="Strength of the links" note="1 means always named together, 0 means no link" columns={[{ key: "name", label: "Skill" }]} rows={d.related}><Bars items={d.related.map((r) => ({ name: r.name, value: r.npmi, hint: `${r.lift.toFixed(1)} times more often than chance` }))} format={(v) => v.toFixed(2)} max={1} /></Panel>
          </div>
          <Notes items={d.notes} />
        </>)}</Load>
    </>
  );
}

function RoleMapTab() {
  const q = useGet<MapData>("graph/role-map?top=70"), [picked, setPicked] = useState<string | null>(null);
  return (
    <Load q={q}>{(d) => (
      <>
        <Panel title="Map of roles" note="Bigger dot = more ads. A line joins roles whose skill profiles are very alike. Colour is the job field. Click a dot to see its neighbours." columns={[{ key: "label", label: "Role" }, { key: "field", label: "Field" }, { key: "ads", label: "Ads", right: true, format: full }]} rows={d.nodes}>
          <RoleMap label="Map of roles joined by similar skill profiles" nodes={d.nodes} links={d.links} onPick={setPicked} /></Panel>
        {picked ? <p className="mt-3 text-[13px]"><Link href="/career-graph" onClick={() => setPicked(null)} className="text-accent">Close</Link> · <Link className="text-accent underline-offset-2 hover:underline" href={`/roadmaps/role/${encodeURIComponent(picked)}`}>Open the roadmap for {d.nodes.find((n) => n.key === picked)?.label}</Link></p> : d.nodes.length === 0 && <Empty />}
        <Notes items={d.notes} />
      </>)}</Load>
  );
}

export default function Page() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("moves");
  return (
    <>
      <Heading title="Career graph" text="Which roles ask for alike skills, which skills go together, and what separates one role from the next, all counted from ads." filters={false} />
      <div role="tablist" aria-label="Views" className="mb-5 inline-flex rounded-lg border border-line bg-card p-0.5 text-[13px]">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} type="button" onClick={() => setTab(k)} className={`rounded-md px-3 py-1.5 ${tab === k ? "bg-wash font-medium text-accent" : "text-soft hover:text-ink"}`}>{l}</button>)}</div>
      {tab === "moves" ? <Moves /> : tab === "skills" ? <Links /> : <RoleMapTab />}
    </>
  );
}
