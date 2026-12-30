"use client";
import { Bookmark, ExternalLink, GitCompare, Search, X } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Heading } from "@/components/shell";
import { Logo, Notes, Skeleton } from "@/components/ui";
import { type Filters, useApi } from "@/lib/api";
import { btn, btn2, call, Card, Err, Field, input, Pill, useGet, useMe } from "@/lib/app";

type Job = { ad_key: number; title: string; employer: string; employer_key: number; country: string | null; place: string | null; posted: string | null; age_days: number | null; fresh: boolean; state: string; url: string | null; job_field: string | null;
  job_level: string | null; work_mode: string; employment_type: string; source: string; pay: { min: number | null; max: number | null; currency: string; period: string } | null };
type Page = { page: number; has_more: boolean; items: Job[]; note: string };
type Detail = Job & { description: string | null; description_note: string; skills_required: string[]; skills_preferred: string[]; last_seen: string | null; status_note: string | null };
const pay = (p: Job["pay"]) => (p ? `${[p.min, p.max].filter((x) => x != null).map((x) => Math.round(x as number).toLocaleString("en-US")).join(" to ")} ${p.currency}/${p.period} (stated in the ad)` : "Pay not stated");
const age = (j: Job) => (j.age_days == null ? "date unknown" : j.age_days === 0 ? "today" : `${j.age_days} days ago`);

function JobModal({ id, onClose, detail, signed, onSave, saved }: { id: number; onClose: () => void; detail: { data?: Detail; isLoading: boolean; error: { message: string } | null }; signed: boolean; onSave: (j: Job) => void; saved: boolean }) {
  const box = useRef<HTMLDivElement>(null), d = detail.data;
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null, lock = document.body.style.overflow;
    document.body.style.overflow = "hidden"; box.current?.focus();
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && box.current) {   // keep the keyboard inside the window
        const f = [...box.current.querySelectorAll<HTMLElement>("a[href],button:not([disabled])")];
        if (!f.length) return;
        const first = f[0], last = f[f.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); } else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("keydown", key); document.body.style.overflow = lock; prev?.focus(); };
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/55 p-3 backdrop-blur-[2px] sm:p-6" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={box} tabIndex={-1} role="dialog" aria-modal="true" aria-label="Job details" data-job={id} className="rise relative flex max-h-[92vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-line bg-card shadow-2xl outline-none">
        <button type="button" aria-label="Close details" onClick={onClose} className="absolute right-3 top-3 z-10 rounded-lg p-2 text-soft hover:bg-hover hover:text-ink"><X size={18} /></button>
        {detail.isLoading ? <div className="space-y-3 p-8" aria-busy="true"><Skeleton className="h-6 w-2/3" /><Skeleton className="h-4 w-1/3" /><Skeleton className="h-40" /></div>
          : !d ? <p role="alert" className="p-8">{detail.error?.message ?? "This job could not be loaded."}</p> : (
          <>
            <header className="flex items-start gap-4 border-b border-line p-5 pr-14 sm:p-6 sm:pr-16"><Logo name={d.employer} size={56} />
              <div className="min-w-0"><h2 className="text-lg font-semibold leading-snug">{d.title}</h2>
                <p className="mt-0.5 text-[13px] text-soft"><Link href={`/companies/${d.employer_key}`} className="font-medium text-ink underline-offset-2 hover:underline">{d.employer}</Link> · {d.place ?? d.country ?? "place not stated"}</p>
                <p className="mt-2 flex flex-wrap gap-1.5"><Pill tone={d.state === "closed" ? "bad" : d.fresh ? "good" : "warn"}>{d.state === "closed" ? "closed" : d.fresh ? `fresh, ${age(d)}` : `older: ${age(d)}`}</Pill>{d.work_mode !== "Not stated" && <Pill>{d.work_mode}</Pill>}{d.job_level && d.job_level !== "Not stated" && <Pill>{d.job_level}</Pill>}<Pill>{d.employment_type.replace("_", " ")}</Pill></p></div></header>
            <div className="min-h-0 flex-1 space-y-5 overflow-y-auto p-5 sm:p-6">
              <dl className="grid gap-x-6 gap-y-3 text-[13px] sm:grid-cols-2">
                {([["Posted", `${d.posted ?? "–"} (${age(d)})`], ["Status", `${d.state}${d.status_note ? `: ${d.status_note}` : ""}`], ["Stated pay", pay(d.pay)], ["Last seen", d.last_seen ?? "–"], ["Job field", d.job_field ?? "–"], ["Source", d.source]] as const).map(([k, v]) => <div key={k}><dt className="text-xs text-soft">{k}</dt><dd className="mt-0.5 font-medium">{v}</dd></div>)}
              </dl>
              {(d.skills_required.length > 0 || d.skills_preferred.length > 0) && <div className="space-y-2">
                {d.skills_required.length > 0 && <div><h3 className="mb-1.5 text-[13px] font-semibold">Skills asked for</h3><ul className="flex flex-wrap gap-1.5">{d.skills_required.map((x) => <li key={x} className="rounded-full bg-wash px-2.5 py-0.5 text-xs text-accent">{x}</li>)}</ul></div>}
                {d.skills_preferred.length > 0 && <div><h3 className="mb-1.5 text-[13px] font-semibold">Nice to have</h3><ul className="flex flex-wrap gap-1.5">{d.skills_preferred.map((x) => <li key={x} className="rounded-full border border-line px-2.5 py-0.5 text-xs">{x}</li>)}</ul></div>}</div>}
              <div><h3 className="mb-1.5 text-[13px] font-semibold">Description</h3><p className="whitespace-pre-line text-[13px] leading-relaxed text-soft">{d.description ?? d.description_note}</p></div>
            </div>
            <footer className="flex flex-wrap items-center gap-2 border-t border-line bg-hover/50 p-4 sm:px-6">
              {d.url && <a href={d.url} target="_blank" rel="noopener noreferrer" className={btn}><ExternalLink size={14} aria-hidden />Open the original posting</a>}
              {signed && <button type="button" className={btn2} onClick={() => onSave(d)}><Bookmark size={14} fill={saved ? "currentColor" : "none"} aria-hidden />{saved ? "Saved" : "Save job"}</button>}
              <button type="button" className={`${btn2} ml-auto`} onClick={onClose}>Close</button>
            </footer>
          </>)}
      </div>
    </div>
  );
}

export default function Page() {
  const sp = useSearchParams(), start: Record<string, string> = { status: "current", sort: "newest", ...(sp.get("q") ? { q: sp.get("q")! } : {}), ...(sp.get("job_field") ? { job_field: sp.get("job_field")! } : {}) };
  const [f, setF] = useState<Record<string, string>>(start), [applied, setApplied] = useState<Record<string, string>>(start);
  const [kind, setKind] = useState("keyword"), [semantic, setSemantic] = useState<{ items: Job[]; note: string } | null>(null), [err, setErr] = useState<unknown>(), [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null), [cmp, setCmp] = useState<number[]>([]), [saved, setSaved] = useState<Set<number>>(new Set());
  const me = useMe(), filters = useApi<Filters>("filters", { status: "current" });
  const q = new URLSearchParams({ ...Object.fromEntries(Object.entries(applied).filter(([, v]) => v)), page: String(page), page_size: "15" });
  const list = useGet<Page>(kind === "keyword" ? `jobs?${q}` : null), detail = useGet<Detail>(open ? `jobs/${open}` : null);
  const items = kind === "keyword" ? list.data?.items : semantic?.items;
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(undefined); setPage(1);
    if (kind === "keyword") setApplied(f);
    else try { setSemantic(await call("POST", "jobs/search", { query: f.q, mode: kind, country: f.country || null, limit: 15 })); } catch (x) { setErr(x); }
  };
  const save = async (j: Job) => { try { await call("POST", "me/saved-jobs", { ad_key: j.ad_key }); setSaved(new Set([...saved, j.ad_key])); } catch (x) { setErr(x); } };
  const chosen = (items ?? []).filter((j) => cmp.includes(j.ad_key));
  return (
    <>
      <Heading title="Job explorer" text="Search the ads we hold. Closed ads are marked, never shown as open." filters={false} />
      <form onSubmit={submit} className="card mb-4 grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4" aria-label="Job search">
        <Field label="Search type"><select className={input} value={kind} onChange={(e) => setKind(e.target.value)}><option value="keyword">Keyword (in the title)</option><option value="semantic">Meaning (semantic)</option><option value="hybrid">Hybrid (keyword + meaning)</option></select></Field>
        <Field label="Words" hint={kind !== "keyword" ? "Describe the job, for example: data analyst who builds dashboards" : undefined}><input className={input} value={f.q ?? ""} onChange={set("q")} maxLength={kind === "keyword" ? 100 : 300} required={kind !== "keyword"} /></Field>
        <Field label="Country"><select className={input} value={f.country ?? ""} onChange={set("country")}><option value="">All</option>{filters.data?.countries.map((c) => <option key={c.name}>{c.name}</option>)}</select></Field>
        {kind === "keyword" && <>
          <Field label="City or place"><input className={input} value={f.city ?? ""} onChange={set("city")} /></Field>
          <Field label="Company"><input className={input} value={f.company ?? ""} onChange={set("company")} /></Field>
          <Field label="Job field (read from title)"><select className={input} value={f.job_field ?? ""} onChange={set("job_field")}><option value="">All</option>{filters.data?.fields.map((c) => <option key={c.name}>{c.name}</option>)}</select></Field>
          <Field label="Level (read from title)"><select className={input} value={f.level ?? ""} onChange={set("level")}><option value="">All</option>{["Intern or trainee", "Entry level", "Senior", "Manager or lead", "Director or executive"].map((x) => <option key={x}>{x}</option>)}</select></Field>
          <Field label="Work mode (from title)"><select className={input} value={f.work_mode ?? ""} onChange={set("work_mode")}><option value="">Any</option><option>Remote</option><option>Hybrid</option></select></Field>
          <Field label="Employment type"><select className={input} value={f.employment_type ?? ""} onChange={set("employment_type")}><option value="">Any</option>{["full_time", "part_time", "contract", "internship", "temporary"].map((x) => <option key={x}>{x}</option>)}</select></Field>
          <Field label="Required skill" hint="One skill the ad names, e.g. SQL"><input className={input} value={f.skills ?? ""} onChange={set("skills")} /></Field>
          <Field label="Stated pay at least" hint="Needs a currency"><span className="flex gap-1"><input className={input} type="number" min={0} value={f.min_pay ?? ""} onChange={set("min_pay")} /><input className={`${input} !w-20`} placeholder="USD" maxLength={3} value={f.salary_currency ?? ""} onChange={(e) => setF({ ...f, salary_currency: e.target.value.toUpperCase() })} aria-label="Currency" /></span></Field>
          <Field label="Posted after"><input className={input} type="date" value={f.posted_after ?? ""} onChange={set("posted_after")} /></Field>
          <Field label="Status"><select className={input} value={f.status} onChange={set("status")}><option value="current">Not known to be closed</option><option value="open">Confirmed open</option><option value="closed">Closed</option><option value="all">All</option></select></Field>
          <Field label="Sort"><select className={input} value={f.sort} onChange={set("sort")}><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="title">Title</option><option value="relevance">Relevance to words</option></select></Field></>}
        <div className="flex items-end gap-2"><button className={btn}><Search size={14} aria-hidden />Search</button><button type="button" className={btn2} onClick={() => { setF({ status: "current", sort: "newest" }); setApplied({ status: "current", sort: "newest" }); setSemantic(null); }}>Reset</button></div>
      </form>
      <Err e={err ?? list.error} />
      {chosen.length >= 2 && <Card title="Comparison" className="mb-4"><div className="overflow-x-auto"><table className="w-full text-[13px]"><thead><tr className="text-left text-soft"><th className="py-1 pr-3">&nbsp;</th>{chosen.map((j) => <th key={j.ad_key} className="py-1 pr-3 font-medium">{j.title}</th>)}</tr></thead><tbody>
        {([["Employer", (j: Job) => j.employer], ["Place", (j: Job) => j.place ?? "–"], ["Posted", (j: Job) => `${j.posted ?? "–"} (${age(j)})`], ["Level", (j: Job) => j.job_level ?? "–"], ["Work mode", (j: Job) => j.work_mode], ["Pay", (j: Job) => pay(j.pay)], ["Status", (j: Job) => j.state]] as [string, (j: Job) => string][]).map(([l, fn]) => <tr key={l} className="border-t border-line/60"><th scope="row" className="py-1 pr-3 text-left font-normal text-soft">{l}</th>{chosen.map((j) => <td key={j.ad_key} className="py-1 pr-3 align-top">{fn(j)}</td>)}</tr>)}</tbody></table></div></Card>}
      <div>
        <div aria-busy={list.isLoading}>
          {list.isLoading && kind === "keyword" ? <ul className="space-y-2" aria-label="Loading">{[0, 1, 2, 3, 4].map((i) => <li key={i} className="card flex gap-3 p-4"><Skeleton className="size-11 shrink-0" /><div className="flex-1 space-y-2"><Skeleton className="h-4 w-2/3" /><Skeleton className="h-3 w-1/3" /><Skeleton className="h-5 w-1/2" /></div></li>)}</ul> : !items?.length ? <p className="card p-8 text-center text-soft">No ads match. Try fewer filters.</p> : (
            <ul className="space-y-2">{items.map((j) => (
              <li key={j.ad_key} className={`card rise p-4 ${open === j.ad_key ? "!border-[var(--s1)] ring-2 ring-[var(--ring)]" : ""}`}>
                <div className="flex items-start justify-between gap-3"><Logo name={j.employer} size={44} />
                  <button type="button" className="min-w-0 flex-1 text-left" onClick={() => setOpen(j.ad_key)}><h3 className="font-semibold">{j.title}</h3><p className="text-[13px] text-soft">{j.employer} · {j.place ?? j.country ?? "place not stated"}</p></button>
                  <span className="flex shrink-0 gap-1">
                    <button type="button" title="Compare" aria-pressed={cmp.includes(j.ad_key)} aria-label={`Compare ${j.title}`} className={`rounded-md p-1.5 ${cmp.includes(j.ad_key) ? "bg-wash" : "hover:bg-hover"}`} onClick={() => setCmp(cmp.includes(j.ad_key) ? cmp.filter((x) => x !== j.ad_key) : [...cmp.slice(-2), j.ad_key])}><GitCompare size={15} /></button>
                    {me.data?.signed_in && <button type="button" title="Save" aria-label={`Save ${j.title}`} className="rounded-md p-1.5 hover:bg-hover" onClick={() => save(j)}><Bookmark size={15} fill={saved.has(j.ad_key) ? "currentColor" : "none"} /></button>}
                  </span>
                </div>
                <p className="mt-2 flex flex-wrap gap-1.5"><Pill tone={j.state === "closed" ? "bad" : j.fresh ? "good" : "warn"}>{j.state === "closed" ? "closed" : j.fresh ? `fresh, ${age(j)}` : `older: ${age(j)}`}</Pill>{j.work_mode !== "Not stated" && <Pill>{j.work_mode}</Pill>}{j.job_level && j.job_level !== "Not stated" && <Pill>{j.job_level}</Pill>}<Pill>{pay(j.pay)}</Pill></p>
              </li>))}</ul>)}
          {kind === "keyword" && <div className="mt-3 flex items-center justify-between text-[13px] text-soft"><span aria-live="polite">Page {page}</span><span className="flex gap-2"><button className={btn2} disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button><button className={btn2} disabled={!list.data?.has_more} onClick={() => setPage(page + 1)}>Next</button></span></div>}
        </div>
        {open && <JobModal id={open} onClose={() => setOpen(null)} detail={detail} signed={!!me.data?.signed_in} onSave={save} saved={saved.has(open)} />}
      </div>
      <Notes items={[list.data?.note ?? semantic?.note ?? "Ads we collected, not the whole market.", "Level, field and work mode are read from the job title by rules (about 89% right in a hand check). Skills are read from the ad text. The link goes to the original page, which may have changed."]} />
    </>
  );
}
