"use client";
import { useState } from "react";
import { Heading } from "@/components/shell";
import { btn, call, Card, Err, Field, Gate, input, useGet } from "@/lib/app";

type Prep = { basis: string; topics: { skill: string; on_your_resume: boolean | null; advice: string | null; practice_prompts: string[] }[]; general_prompts: string[]; notes: string[] };
type Chk = { words: number; has: Record<string, boolean>; has_a_figure: boolean; notes: string[]; not: string };
function Inner() {
  const resumes = useGet<{ resumes: { resume_id: number; filename: string }[] }>("resumes"), filters = useGet<{ countries: { name: string }[]; fields: { name: string }[] }>("filters");
  const [f, setF] = useState({ resume_id: "", country: "", job_field: "", ad_key: "" }), [prep, setPrep] = useState<Prep | null>(null), [err, setErr] = useState<unknown>(), [busy, setBusy] = useState(false);
  const [ans, setAns] = useState(""), [chk, setChk] = useState<Chk | null>(null);
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const run = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(undefined); setBusy(true); setPrep(null);
    try { setPrep(await call<Prep>("POST", "interviews/prep", { ad_key: f.ad_key ? Number(f.ad_key) : null, country: f.country || null, job_field: f.job_field || null, resume_id: f.resume_id ? Number(f.resume_id) : null, topics: 6 })); } catch (x) { setErr(x); } finally { setBusy(false); }
  };
  return (
    <>
      <Heading title="Interview preparation" text="Topics come from what real ads ask for. The practice prompts are fixed templates, not predicted questions, and there is no mock interviewer." filters={false} />
      <form onSubmit={run} className="mb-4 grid gap-3 card p-4 sm:grid-cols-4">
        <Field label="Country"><select className={input} value={f.country} onChange={set("country")}><option value="">All</option>{filters.data?.countries.map((c) => <option key={c.name}>{c.name}</option>)}</select></Field>
        <Field label="Job field"><select className={input} value={f.job_field} onChange={set("job_field")}><option value="">All</option>{filters.data?.fields.map((c) => <option key={c.name}>{c.name}</option>)}</select></Field>
        <Field label="Or one job's number" hint="From the job explorer URL or details"><input className={input} inputMode="numeric" pattern="[0-9]*" value={f.ad_key} onChange={set("ad_key")} /></Field>
        <Field label="Resume (optional)"><select className={input} value={f.resume_id} onChange={set("resume_id")}><option value="">None</option>{resumes.data?.resumes.map((r) => <option key={r.resume_id} value={r.resume_id}>{r.filename}</option>)}</select></Field>
        <div><button className={btn} disabled={busy}>{busy ? "Working…" : "Make my practice list"}</button></div>
      </form>
      <Err e={err} />
      {prep && <div className="space-y-4">
        <p className="text-[13px] text-soft">Based on: {prep.basis}</p>
        {prep.topics.map((t) => <Card key={t.skill} title={t.skill} note={t.advice ?? undefined}><ul className="list-disc space-y-1 pl-5 text-[13px]">{t.practice_prompts.map((p) => <li key={p}>{p}</li>)}</ul></Card>)}
        <Card title="General prompts"><ul className="list-disc space-y-1 pl-5 text-[13px]">{prep.general_prompts.map((p) => <li key={p}>{p}</li>)}</ul></Card>
        <ul className="list-disc pl-5 text-[12px] text-soft">{prep.notes.map((n) => <li key={n}>{n}</li>)}</ul></div>}
      <Card title="Check a written answer" note="Simple visible rules: length, situation, action and result words, a figure, 'I' versus 'we'. It is not a grade. Nothing is stored." className="mt-6">
        <label htmlFor="ans" className="sr-only">Your answer</label>
        <textarea id="ans" className={`${input} !h-36 py-2`} maxLength={3000} value={ans} onChange={(e) => setAns(e.target.value)} placeholder="Type or paste your practice answer" />
        <button className={`${btn} mt-2`} disabled={!ans.trim()} onClick={async () => { setErr(undefined); try { setChk(await call<Chk>("POST", "interviews/check-answer", { answer: ans })); } catch (x) { setErr(x); } }}>Check</button>
        {chk && <div className="mt-3 text-[13px]"><p>{chk.words} words. Situation {chk.has.situation ? "found" : "not found"}, action {chk.has.action ? "found" : "not found"}, result {chk.has.result ? "found" : "not found"}, figure {chk.has_a_figure ? "found" : "not found"}.</p><ul className="mt-1 list-disc pl-5">{chk.notes.map((n) => <li key={n}>{n}</li>)}</ul><p className="mt-2 text-soft">{chk.not}</p></div>}
      </Card>
    </>
  );
}
export default function Page() { return <Gate need="candidate" guest><Inner /></Gate>; }
