"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Heading } from "@/components/shell";
import { Donut } from "@/components/charts";
import { Bars, Logo, Notes, Tile } from "@/components/ui";
import { full } from "@/lib/api";
import { Card, useGet } from "@/lib/app";

type C = { name: string; totals: { active: number; closed: number; with_pay: number }; by_country: { name: string; ads: number }[]; by_job_field: { name: string; ads: number }[]; work_mode: { name: string; ads: number }[]; levels: { name: string; ads: number }[];
  top_skills: { skill: string; ads: number }[]; hiring_by_month: { month: string; ads: number }[]; similar_employers: { employer_key: number; employer: string; ads: number }[]; similar_basis: string | null; notes: string[] };
const bars = (x: { name: string; ads: number }[]) => <Bars items={x.map((i) => ({ name: i.name, value: i.ads }))} format={full} />;

export default function Page() {
  const { id } = useParams<{ id: string }>(), q = useGet<C>(`companies/${id}`);
  if (q.isLoading) return <div aria-busy="true" className="h-64 animate-pulse card" />;
  if (!q.data) return <p role="alert">{q.error?.message ?? "Company not found."}</p>;
  const d = q.data;
  return (
    <>
      <div className="flex items-start gap-4"><Logo name={d.name} size={52} /><div className="min-w-0 flex-1"><Heading title={d.name} text="What our ads show about this employer. No verified company details or career page are collected." filters={false} /></div></div>
      <div className="mb-5 grid gap-3 sm:grid-cols-3"><Tile label="Ads not known to be closed" value={full(d.totals.active)} /><Tile label="Closed ads" value={full(d.totals.closed)} /><Tile label="Ads that state pay" value={full(d.totals.with_pay)} /></div>
      <div className="grid gap-5 md:grid-cols-2">
        <Card title="Countries">{bars(d.by_country)}</Card><Card title="Job fields (read from titles)">{bars(d.by_job_field)}</Card>
        <Card title="Levels (read from titles)">{bars(d.levels)}</Card><Card title="Work mode (from titles)"><Donut label="Work mode named in titles" items={d.work_mode.map((i) => ({ name: i.name, value: i.ads }))} height={200} /></Card>
        <Card title="Skills named most often" note="Share of readable ads is not shown for a single employer; these are counts of ads.">{d.top_skills.length ? <Bars items={d.top_skills.map((i) => ({ name: i.skill, value: i.ads }))} format={full} /> : <p className="text-soft">No skills could be read.</p>}</Card>
        <Card title="Ads posted per month" note="Missing months are missing collection, not missing hiring.">{d.hiring_by_month.length ? <Bars items={d.hiring_by_month.map((i) => ({ name: i.month, value: i.ads }))} format={full} /> : <p className="text-soft">No posting dates.</p>}</Card>
      </div>
      <Card title="Similar employers" note={d.similar_basis ?? undefined} className="mt-5"><ul className="flex flex-wrap gap-2">{d.similar_employers.map((s) => <li key={s.employer_key}><Link className="rounded-full border border-line px-3 py-1 text-[13px] hover:bg-hover" href={`/companies/${s.employer_key}`}>{s.employer}</Link></li>)}</ul></Card>
      <Notes items={d.notes} />
    </>
  );
}
