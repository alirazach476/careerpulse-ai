"use client";
import { Download, Trash2, Upload } from "lucide-react";
import { useState } from "react";
import { Heading } from "@/components/shell";
import { btn, btn2, call, Card, day, download, Err, Field, Gate, input, Pill, useGet } from "@/lib/app";
import { useQueryClient } from "@tanstack/react-query";

type Sk = Record<string, { surface: string; source: string }>;
type Prof = { skills: Sk; words: number; estimated_years_from_dates: number | null; degrees_mentioned: string[]; certifications: string[]; languages: string[]; experience_entries: string[]; notes: string[]; has_email: boolean; has_phone: boolean };
type Comp = { score: number; present: string[]; missing: string[] };
type R = { resume_id: number; filename: string; size_bytes: number; uploaded_at: string; retain_until: string };
type Full = R & { profile: Prof; completeness: Comp; hints: string[]; occupation?: { job_field?: string; note: string; error?: string } };
type Cov = { completeness: Comp; keyword_coverage: { available: boolean; reason?: string; target?: string; required_or_technical?: { coverage: number | null; matched: string[]; missing: string[] }; not?: string }; hints: string[]; occupation: { job_field?: string; note: string }; disclaimer: string };

function Inner() {
  const qc = useQueryClient(), list = useGet<{ resumes: R[] }>("resumes");
  const [sel, setSel] = useState<number | null>(null), [err, setErr] = useState<unknown>(), [busy, setBusy] = useState(false), [consent, setConsent] = useState(false), [days, setDays] = useState("90");
  const [fresh, setFresh] = useState<Full | null>(null), [cov, setCov] = useState<Cov | null>(null), [target, setTarget] = useState({ job_field: "", country: "" }), [skill, setSkill] = useState("");
  const detail = useGet<Full>(sel ? `resumes/${sel}` : null);
  const cur = detail.data ?? (fresh && fresh.resume_id === sel ? fresh : null);
  const [skills, setSkills] = useState<string[] | null>(null);
  const shown = skills ?? Object.keys(cur?.profile.skills ?? {});
  const reload = () => qc.invalidateQueries({ queryKey: ["g"] });
  const upload = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault(); setErr(undefined); setBusy(true);
    const fd = new FormData(e.currentTarget); fd.set("consent", String(consent)); fd.set("retain_days", days);
    try { const r = await call<Full>("POST", "resumes/upload", undefined, fd); setFresh(r); setSel(r.resume_id); setSkills(null); setCov(null); reload(); (e.target as HTMLFormElement).reset(); setConsent(false); } catch (x) { setErr(x); } finally { setBusy(false); }
  };
  const saveSkills = async () => { try { await call("PUT", `resumes/${sel}/profile`, { profile: { ...cur!.profile, skills: Object.fromEntries(shown.map((k) => [k, cur!.profile.skills[k] ?? { surface: k, source: "added by you" }])) } }); setSkills(null); qc.invalidateQueries({ queryKey: ["g"] }); setFresh(null); } catch (x) { setErr(x); } };
  const analyze = async () => { setErr(undefined); try { setCov(await call<Cov>("POST", "resumes/analyze", { resume_id: sel, job_field: target.job_field || null, country: target.country || null })); } catch (x) { setErr(x); } };
  const del = async (id: number) => { if (!confirm("Delete this resume and everything read from it?")) return; try { await call("DELETE", `resumes/${id}`); if (sel === id) { setSel(null); setFresh(null); } reload(); } catch (x) { setErr(x); } };
  const report = async (fmt = "md") => { if (fmt === "pdf") { const q = new URLSearchParams(Object.entries(target).filter(([, v]) => v)); q.set("format", "pdf"); const r = await fetch(`/api/v1/resumes/${sel}/report?${q}`, { credentials: "include" }); if (r.ok) download("resume-check.pdf", await r.blob(), "application/pdf"); else setErr(new Error("The PDF could not be made.")); return; } const r = await fetch(`/api/v1/resumes/${sel}/report?${new URLSearchParams(Object.entries(target).filter(([, v]) => v))}`, { credentials: "include" }); download("resume-check.md", await r.text(), "text/markdown"); };
  return (
    <>
      <Heading title="Resume" text="Upload a resume to check it and to get matched. It is stored encrypted, only you can open it, and it is never used to train anything." filters={false} />
      <Err e={err} />
      <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
        <div className="space-y-4">
          <Card title="Upload">
            <form onSubmit={upload} className="space-y-3">
              <Field label="File" hint="PDF, DOCX or TXT, up to 2 MB. Scans are read with OCR on this server, which can misread words: check the skills it finds."><input required name="file" type="file" accept=".pdf,.docx,.txt" className={input} /></Field>
              <Field label="Keep it for"><select className={input} value={days} onChange={(e) => setDays(e.target.value)}>{[7, 30, 90, 180, 365].map((d) => <option key={d} value={d}>{d} days, then it is deleted</option>)}</select></Field>
              <label className="flex gap-2 text-[13px]"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} required className="mt-0.5" /><span>I agree that the platform stores this resume, encrypted, for the time chosen. I can delete it at any time.</span></label>
              <button className={btn} disabled={busy || !consent}><Upload size={14} aria-hidden />{busy ? "Reading…" : "Upload and read"}</button>
            </form>
          </Card>
          <Card title="Your resumes">{!list.data?.resumes.length ? <p className="text-[13px] text-soft">None yet. (You can keep up to 5.)</p> : <ul className="space-y-1">{list.data.resumes.map((r) => (
            <li key={r.resume_id} className="flex items-center justify-between gap-2"><button className={`min-w-0 truncate text-left text-[13px] underline ${sel === r.resume_id ? "font-semibold" : ""}`} onClick={() => { setSel(r.resume_id); setFresh(null); setSkills(null); setCov(null); }}>{r.filename}</button>
              <span className="flex items-center gap-1 text-[11px] text-soft">until {day(r.retain_until)}<button aria-label={`Delete ${r.filename}`} className="rounded p-1 hover:bg-hover" onClick={() => del(r.resume_id)}><Trash2 size={14} /></button></span></li>))}</ul>}</Card>
        </div>
        <div className="space-y-4">
          {!cur ? <p className="card p-8 text-center text-soft">{sel && detail.isLoading ? "Loading…" : "Upload or choose a resume."}</p> : <>
            <Card title="What we read from it" note={cur.profile.notes.join(" ")}>
              <p className="mb-2 text-[13px]"><b>Skills ({shown.length}).</b> Remove wrong ones, add ones we missed. Everything here is yours to edit, and matching uses your edited list.</p>
              <ul className="flex flex-wrap gap-1.5">{shown.map((s) => <li key={s}><button className="rounded-full border border-line px-2.5 py-0.5 text-[12px] hover:bg-hover" aria-label={`Remove ${s}`} onClick={() => setSkills(shown.filter((x) => x !== s))}>{s} ×</button></li>)}</ul>
              <div className="mt-3 flex gap-2"><input className={`${input} max-w-xs`} aria-label="Add a skill" value={skill} maxLength={40} onChange={(e) => setSkill(e.target.value)} placeholder="Add a skill you really have" />
                <button className={btn2} type="button" onClick={() => { const s = skill.trim(); if (s && !shown.some((x) => x.toLowerCase() === s.toLowerCase())) setSkills([...shown, s]); setSkill(""); }}>Add</button>
                {skills && <button className={btn} type="button" onClick={saveSkills}>Save changes</button>}</div>
              <dl className="mt-4 grid grid-cols-[10rem_1fr] gap-y-1 text-[13px]"><dt className="text-soft">Words</dt><dd>{cur.profile.words}</dd><dt className="text-soft">Years (from dates)</dt><dd>{cur.profile.estimated_years_from_dates ?? "not found"}</dd><dt className="text-soft">Degrees mentioned</dt><dd>{cur.profile.degrees_mentioned.join(", ") || "none found"}</dd><dt className="text-soft">Certifications</dt><dd>{cur.profile.certifications.join(", ") || "none found"}</dd><dt className="text-soft">Contact details</dt><dd>email {cur.profile.has_email ? "found" : "not found"}, phone {cur.profile.has_phone ? "found" : "not found"} (not stored)</dd></dl>
            </Card>
            <Card title="Completeness" note="Share of an 8-item checklist found. It is not a quality score and not an ATS score."><p className="num text-2xl font-semibold">{Math.round(cur.completeness.score * 100)}%</p>
              <p className="mt-1 flex flex-wrap gap-1.5">{cur.completeness.present.map((x) => <Pill key={x} tone="good">{x}</Pill>)}{cur.completeness.missing.map((x) => <Pill key={x} tone="warn">missing: {x}</Pill>)}</p>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-[13px]">{cur.hints.map((h) => <li key={h}>{h}</li>)}</ul></Card>
            <Card title="Keyword coverage" note="Compares your skills with the skills ads name most often, or with one ad.">
              <div className="flex flex-wrap items-end gap-2"><Field label="Country"><input className={input} value={target.country} onChange={(e) => setTarget({ ...target, country: e.target.value })} placeholder="e.g. United States" /></Field><Field label="Job field"><input className={input} value={target.job_field} onChange={(e) => setTarget({ ...target, job_field: e.target.value })} placeholder="e.g. Data & Analytics" /></Field><button className={btn} onClick={analyze}>Check coverage</button><button className={btn2} onClick={() => report()}><Download size={14} aria-hidden />Report (.md)</button><button className={btn2} onClick={() => report("pdf")}><Download size={14} aria-hidden />Report (.pdf)</button></div>
              {cov && (cov.keyword_coverage.available ? <div className="mt-3 text-[13px]"><p>Against: <b>{cov.keyword_coverage.target}</b>. Matched {cov.keyword_coverage.required_or_technical?.matched.length}, coverage {Math.round((cov.keyword_coverage.required_or_technical?.coverage ?? 0) * 100)}%.</p>
                <p className="mt-1"><b>Not on your resume:</b> {cov.keyword_coverage.required_or_technical?.missing.join(", ") || "none"}. Add one only if you really have it.</p><p className="mt-2 text-soft">{cov.keyword_coverage.not}</p>
                {cov.occupation.job_field && <p className="mt-2">Model guess of your field: <b>{cov.occupation.job_field}</b>. <span className="text-soft">{cov.occupation.note}</span></p>}</div> : <p className="mt-3 text-[13px]">{cov.keyword_coverage.reason}</p>)}
            </Card></>}
        </div>
      </div>
    </>
  );
}
export default function Page() { return <Gate need="candidate" guest><Inner /></Gate>; }
