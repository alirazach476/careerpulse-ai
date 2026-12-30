"use client";
import { Bookmark, EyeOff, ExternalLink, ThumbsDown, ThumbsUp } from "lucide-react";
import { useState } from "react";
import { Heading } from "@/components/shell";
import { btn, btn2, call, Card, Err, Field, Gate, input, Pill, useGet } from "@/lib/app";

type Item = { ad_key: number; title: string; employer: string; place: string | null; url: string | null; age_days: number | null; fresh: boolean; compatibility: number; components: Record<string, number | null>; matched_required: string[]; missing_required: string[]; missing_preferred: string[];
  pay: { min: number | null; max: number | null; currency: string; period: string } | null; explanation: string; source: string | null };
type Out = { items: Item[]; weights_used: Record<string, number>; dropped_by_constraints: Record<string, number>; years_of_experience_used: number | null; notes: string[] };
const LABEL: Record<string, string> = { required_skills: "Required skills", semantic: "Text similarity", experience: "Experience", location_and_mode: "Location and work mode" };

function Inner() {
  const resumes = useGet<{ resumes: { resume_id: number; filename: string }[] }>("resumes"), countries = useGet<{ countries: { name: string }[] }>("filters");
  const [f, setF] = useState({ resume_id: "", country: "", work_mode: "any", cities: "", min_pay: "", pay_currency: "", exclude: "" });
  const [w, setW] = useState<Record<string, number>>({ required_skills: 45, semantic: 25, experience: 15, location_and_mode: 10 });
  const [out, setOut] = useState<Out | null>(null), [err, setErr] = useState<unknown>(), [busy, setBusy] = useState(false), [done, setDone] = useState<Record<number, string>>({});
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const run = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(undefined); setBusy(true); setOut(null);
    try {
      setOut(await call<Out>("POST", "recommendations/jobs", { resume_id: Number(f.resume_id), country: f.country || null, work_mode: f.work_mode, cities: f.cities.split(",").map((x) => x.trim()).filter(Boolean).slice(0, 5), min_pay: f.min_pay ? Number(f.min_pay) : null, pay_currency: f.pay_currency || null,
        exclude_words: f.exclude.split(",").map((x) => x.trim()).filter(Boolean).slice(0, 10), weights: { ...w, education: 0 }, limit: 10 }));
    } catch (x) { setErr(x); } finally { setBusy(false); }
  };
  const act = async (j: Item, what: "save" | "dismiss" | "relevant" | "not_relevant") => {
    try { if (what === "save") await call("POST", "me/saved-jobs", { ad_key: j.ad_key }); else await call("POST", "me/feedback", { ad_key: j.ad_key, kind: what }); setDone({ ...done, [j.ad_key]: what }); } catch (x) { setErr(x); }
  };
  const pay = (p: Item["pay"]) => (p ? `${[p.min, p.max].filter((x) => x != null).map((x) => Math.round(x as number).toLocaleString("en-US")).join(" to ")} ${p.currency}/${p.period}` : "pay not stated");
  return (
    <>
      <Heading title="Recommended jobs" text="Open ads ranked by how well your listed skills and resume text fit. This is compatibility, not the chance of being hired." filters={false} />
      <form onSubmit={run} className="mb-4 grid gap-3 card p-4 sm:grid-cols-2 lg:grid-cols-4" aria-label="Recommendation settings">
        <Field label="Resume"><select required className={input} value={f.resume_id} onChange={set("resume_id")}><option value="">Choose…</option>{resumes.data?.resumes.map((r) => <option key={r.resume_id} value={r.resume_id}>{r.filename}</option>)}</select></Field>
        <Field label="Country" hint="Matching is done within one country"><select required className={input} value={f.country} onChange={set("country")}><option value="">Choose…</option>{countries.data?.countries.map((c) => <option key={c.name}>{c.name}</option>)}</select></Field>
        <Field label="Work mode"><select className={input} value={f.work_mode} onChange={set("work_mode")}><option value="any">Any</option><option>Remote</option><option>Hybrid</option></select></Field>
        <Field label="Cities (comma separated)"><input className={input} value={f.cities} onChange={set("cities")} /></Field>
        <Field label="Pay at least" hint="Only ads that state pay in this currency pass"><span className="flex gap-1"><input className={input} type="number" min={0} value={f.min_pay} onChange={set("min_pay")} /><input className={`${input} !w-20`} maxLength={3} placeholder="USD" aria-label="Currency" value={f.pay_currency} onChange={(e) => setF({ ...f, pay_currency: e.target.value.toUpperCase() })} /></span></Field>
        <Field label="Leave out words in the title"><input className={input} value={f.exclude} onChange={set("exclude")} placeholder="sales, driver" /></Field>
        <fieldset className="sm:col-span-2"><legend className="mb-1 text-[12px] font-medium text-soft">Weights (your choice; the shares are normalised)</legend>
          <div className="grid grid-cols-2 gap-x-4 gap-y-1">{Object.entries(LABEL).map(([k, l]) => <label key={k} className="flex items-center gap-2 text-[12px]"><span className="w-36">{l}</span><input type="range" min={0} max={100} value={w[k]} onChange={(e) => setW({ ...w, [k]: Number(e.target.value) })} className="flex-1" /><span className="num w-7">{w[k]}</span></label>)}
            <p className="col-span-2 text-[12px] text-soft">Education: not scored. Ads carry no reliable education requirement, so its share goes to the others.</p></div></fieldset>
        <div className="flex items-end"><button className={btn} disabled={busy}>{busy ? "Matching… (the first run can take about a minute)" : "Find jobs"}</button></div>
      </form>
      <Err e={err} />
      {out && <>
        <p className="mb-3 text-[13px] text-soft">Weights used: {(() => { const t = Object.values(out.weights_used).reduce((a, b) => a + b, 0) || 1; return Object.entries(out.weights_used).map(([k, v]) => `${LABEL[k] ?? k} ${Math.round((v / t) * 100)}%`).join(", "); })()}. Left out by your rules: {Object.entries(out.dropped_by_constraints).filter(([, v]) => v).map(([k, v]) => `${v} ${k}`).join(", ") || "none"}.</p>
        {!out.items.length ? <p className="card p-8 text-center text-soft">Nothing passed your rules. Loosen one of them.</p> :
          <ol className="space-y-3">{out.items.map((j, i) => (
            <li key={j.ad_key} className="card p-4">
              <div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="font-semibold">{i + 1}. {j.title}</h3><p className="text-[13px] text-soft">{j.employer} · {j.place ?? "place not stated"} · {pay(j.pay)}</p></div>
                <div className="text-right"><p className="num text-2xl font-semibold">{Math.round(j.compatibility * 100)}%</p><p className="text-[11px] text-soft">compatibility</p></div></div>
              <p className="mt-2 text-[13px]">{j.explanation}</p>
              <dl className="mt-2 grid gap-x-4 gap-y-0.5 text-[12px] sm:grid-cols-2">{Object.entries(j.components).map(([k, v]) => <div key={k} className="flex justify-between border-b border-line/50"><dt className="text-soft">{LABEL[k] ?? k}</dt><dd className="num">{v == null ? "not scored" : `${Math.round(v * 100)}%`}</dd></div>)}<div className="flex justify-between border-b border-line/50"><dt className="text-soft">Education</dt><dd>not scored</dd></div></dl>
              <p className="mt-2 text-[13px]"><b>You list:</b> {j.matched_required.join(", ") || "none of the required skills"}</p>
              <p className="text-[13px]"><b>Ad asks for, you do not list:</b> {j.missing_required.join(", ") || "nothing"}{j.missing_preferred.length ? ` · preferred: ${j.missing_preferred.join(", ")}` : ""}</p>
              <p className="mt-2 flex flex-wrap items-center gap-2"><Pill tone={j.fresh ? "good" : "warn"}>{j.age_days == null ? "date unknown" : `${j.age_days} days old`}</Pill>{j.source && <Pill>{j.source}</Pill>}
                {done[j.ad_key] ? <span className="text-[12px] text-soft" aria-live="polite">Done: {done[j.ad_key]}</span> : <span className="flex gap-1">
                  <button className={btn2} onClick={() => act(j, "save")}><Bookmark size={14} aria-hidden />Save</button><button className={btn2} onClick={() => act(j, "relevant")}><ThumbsUp size={14} aria-hidden />Relevant</button><button className={btn2} onClick={() => act(j, "not_relevant")}><ThumbsDown size={14} aria-hidden />Not relevant</button><button className={btn2} onClick={() => act(j, "dismiss")}><EyeOff size={14} aria-hidden />Hide</button></span>}
                {j.url && <a href={j.url} target="_blank" rel="noopener noreferrer" className={btn2}><ExternalLink size={14} aria-hidden />Original posting</a>}</p>
            </li>))}</ol>}
        <Card className="mt-4" title="Read this">{<ul className="list-disc space-y-1 pl-5 text-[13px]">{out.notes.map((n) => <li key={n}>{n}</li>)}</ul>}</Card></>}
    </>
  );
}
export default function Page() { return <Gate need="candidate"><Inner /></Gate>; }
