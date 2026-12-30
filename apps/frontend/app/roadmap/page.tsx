"use client";
import { useEffect, useState } from "react";
import { Heading } from "@/components/shell";
import { btn, call, Card, Err, Field, Gate, input, useGet } from "@/lib/app";

type Gap = { gap: { skill: string; share_of_ads?: number }[]; soft_skills_not_listed?: { skill: string }[]; note: string; skills_used: string[] };
type Road = { steps: { order: number; skill: string; share_of_ads: number | null; often_named_with: string[] }[]; not_included: string[]; note: string; target: { country: string | null; job_field: string | null } };
function Inner() {
  const resumes = useGet<{ resumes: { resume_id: number; filename: string }[] }>("resumes"), filters = useGet<{ countries: { name: string }[]; fields: { name: string }[] }>("filters");
  const [f, setF] = useState({ resume_id: "", country: "", job_field: "" }), [gap, setGap] = useState<Gap | null>(null), [road, setRoad] = useState<Road | null>(null), [err, setErr] = useState<unknown>(), [busy, setBusy] = useState(false), [ticks, setTicks] = useState<string[]>([]);
  useEffect(() => { try { setTicks(JSON.parse(localStorage.getItem("cp_roadmap") ?? "[]")); } catch { /* none */ } }, []);
  const tick = (s: string) => { const n = ticks.includes(s) ? ticks.filter((x) => x !== s) : [...ticks, s]; setTicks(n); localStorage.setItem("cp_roadmap", JSON.stringify(n)); };
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const run = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(undefined); setBusy(true); setGap(null); setRoad(null);
    const body = { resume_id: Number(f.resume_id), country: f.country || null, job_field: f.job_field || null };
    try { setGap(await call<Gap>("POST", "career/skill-gap", body)); setRoad(await call<Road>("POST", "career/roadmap", body)); } catch (x) { setErr(x); } finally { setBusy(false); }
  };
  return (
    <>
      <Heading title="Skill gap and roadmap" text="Skills the ads in a market name often that your resume does not list, in order of how many ads name them." filters={false} />
      <form onSubmit={run} className="mb-4 grid gap-3 card p-4 sm:grid-cols-4">
        <Field label="Resume"><select required className={input} value={f.resume_id} onChange={set("resume_id")}><option value="">Choose…</option>{resumes.data?.resumes.map((r) => <option key={r.resume_id} value={r.resume_id}>{r.filename}</option>)}</select></Field>
        <Field label="Country"><select className={input} value={f.country} onChange={set("country")}><option value="">All</option>{filters.data?.countries.map((c) => <option key={c.name}>{c.name}</option>)}</select></Field>
        <Field label="Job field" hint="Pick your field, or the list shows what ads name across all fields"><select className={input} value={f.job_field} onChange={set("job_field")}><option value="">All</option>{filters.data?.fields.map((c) => <option key={c.name}>{c.name}</option>)}</select></Field>
        <div className="flex items-end"><button className={btn} disabled={busy}>{busy ? "Working…" : "Show my gap"}</button></div>
      </form>
      <Err e={err} />
      {gap && <Card title="Skills the ads name that you do not list" note={gap.note}>{!gap.gap.length ? <p className="text-[13px]">No gap found in this market.</p> : <ul className="space-y-1 text-[13px]">{gap.gap.map((g) => <li key={g.skill} className="flex justify-between border-b border-line/50 py-1"><span>{g.skill}</span><span className="num text-soft">{g.share_of_ads != null ? `named in ${(g.share_of_ads * 100).toFixed(0)}% of ads read` : ""}</span></li>)}</ul>}
        {gap.soft_skills_not_listed?.length ? <p className="mt-2 text-[13px] text-soft">Soft skills the ads mention that you do not list: {gap.soft_skills_not_listed.map((x) => x.skill).join(", ")}.</p> : null}</Card>}
      {road && <Card className="mt-4" title="Learning order" note={road.note}><ol className="space-y-2 text-[13px]">{road.steps.map((s) => (
        <li key={s.skill}><label className="flex items-start gap-2"><input type="checkbox" className="mt-1" checked={ticks.includes(s.skill)} onChange={() => tick(s.skill)} /><span><b className={ticks.includes(s.skill) ? "line-through" : ""}>{s.order}. {s.skill}</b>{s.share_of_ads != null && <span className="text-soft"> · in {(s.share_of_ads * 100).toFixed(0)}% of ads</span>}{s.often_named_with.length > 0 && <span className="block text-soft">Often named with: {s.often_named_with.join(", ")}</span>}</span></label></li>))}</ol>
        <p className="mt-3 text-[12px] text-soft">Progress is kept in this browser only. Not included: {road.not_included.join("; ")}.</p></Card>}
    </>
  );
}
export default function Page() { return <Gate need="candidate"><Inner /></Gate>; }
