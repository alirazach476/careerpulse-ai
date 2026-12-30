"use client";
import { ArrowRight, Compass, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Heading } from "@/components/shell";
import { Empty, Load, Logo, Notes } from "@/components/ui";
import { full, short } from "@/lib/api";
import { Field, input, useGet } from "@/lib/app";

export type PathRow = { kind: "field" | "role"; name: string; label: string; ads: number; ads_with_skills: number; pay: { currency: string; median: number; ads: number } | null };
const title = (s: string) => (s === s.toLowerCase() ? s.replace(/\b\p{L}/gu, (m) => m.toUpperCase()) : s);

export function PathCard({ p }: { p: PathRow }) {
  return (
    <Link href={`/roadmaps/${p.kind}/${encodeURIComponent(p.name)}`} className="card rise group flex flex-col gap-3 p-4 hover:border-[var(--s1)]">
      <div className="flex items-center gap-3"><Logo name={p.label} /><div className="min-w-0"><h3 className="truncate font-semibold">{title(p.label)}</h3><p className="text-xs text-soft">{p.kind === "field" ? "Job field" : "Role"}</p></div></div>
      <dl className="grid grid-cols-2 gap-2 text-xs"><div><dt className="text-soft">Ads that name skills</dt><dd className="num text-[13px] font-medium">{full(p.ads_with_skills)}</dd></div>
        <div><dt className="text-soft">Median stated pay</dt><dd className="num text-[13px] font-medium">{p.pay ? `${short(p.pay.median)} ${p.pay.currency}` : "not enough ads"}</dd></div></dl>
      <span className="mt-auto inline-flex items-center gap-1 text-[13px] text-accent">See the roadmap <ArrowRight size={14} className="transition-transform group-hover:translate-x-0.5" aria-hidden /></span>
    </Link>
  );
}

export default function Page() {
  const [s, setS] = useState(""), [kind, setKind] = useState<"field" | "role">("field");
  const q = useGet<{ items: PathRow[]; note: string }>(`roadmaps?kind=${kind}${s.length > 1 ? `&search=${encodeURIComponent(s)}` : ""}`);
  return (
    <>
      <Heading title="Career roadmaps" text="For every job field and common role: the skills ads ask for, grouped from foundation to specialist, counted from the ads we hold." filters={false} />
      <div className="mb-5 flex flex-wrap items-end gap-3">
        <div role="tablist" aria-label="Kind of roadmap" className="flex rounded-lg border border-line bg-card p-0.5 text-[13px]">
          {([["field", "Job fields"], ["role", "Roles"]] as const).map(([k, l]) => <button key={k} role="tab" aria-selected={kind === k} type="button" onClick={() => setKind(k)} className={`rounded-md px-3 py-1.5 ${kind === k ? "bg-wash font-medium text-accent" : "text-soft hover:text-ink"}`}>{l}</button>)}
        </div>
        <div className="w-full max-w-xs"><Field label={`Search ${kind === "field" ? "fields" : "roles"}`}><span className="relative block"><Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-soft" aria-hidden /><input className={`${input} pl-8`} value={s} maxLength={60} onChange={(e) => setS(e.target.value)} placeholder={kind === "field" ? "for example Healthcare" : "for example data engineer"} /></span></Field></div>
      </div>
      <Load q={q}>{(d) => d.items.length === 0 ? <Empty icon={Compass} title="No roadmap found" text="Try another word, or switch between fields and roles." /> : (
        <>
          <p className="mb-3 text-[13px] text-soft">{d.items.length} {kind === "field" ? "job fields" : "roles"}, most ads first.</p>
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">{d.items.map((p) => <li key={p.name}><PathCard p={p} /></li>)}</ul>
          <Notes items={[d.note, "A roadmap is built only from ads that name skills. It shows what ads ask for, not a guaranteed route into a job."]} />
        </>)}</Load>
    </>
  );
}
