"use client";
import { useState } from "react";
import { Heading } from "@/components/shell";
import { btn, callBlob, Card, download, Err, Field, Gate, input, useGet } from "@/lib/app";

function Inner() {
  const filters = useGet<{ countries: { name: string }[]; fields: { name: string }[] }>("filters");
  const [f, setF] = useState({ kind: "market", country: "", job_field: "", employer: "", format: "md" }), [err, setErr] = useState<unknown>(), [busy, setBusy] = useState(false), [ok, setOk] = useState("");
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const go = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(undefined); setOk(""); setBusy(true);
    try { const b = await callBlob("reports/generate", { ...f, country: f.country || null, job_field: f.job_field || null, employer: f.employer || null }); download(`${f.kind}-report.${f.format}`, b); setOk("The file was downloaded."); } catch (x) { setErr(x); } finally { setBusy(false); }
  };
  return (
    <>
      <Heading title="Reports" text="Build a file from the current data. Each report lists its sample sizes and limits." filters={false} />
      <Card><form onSubmit={go} className="grid gap-3 sm:grid-cols-3">
        <Field label="Report"><select className={input} value={f.kind} onChange={set("kind")}><option value="market">Market summary</option><option value="skills">Skills demand</option><option value="salary">Stated pay</option><option value="company">Company (name needed)</option><option value="regional">Regional</option></select></Field>
        <Field label="Country"><select className={input} value={f.country} onChange={set("country")}><option value="">All</option>{filters.data?.countries.map((c) => <option key={c.name}>{c.name}</option>)}</select></Field>
        <Field label="Job field"><select className={input} value={f.job_field} onChange={set("job_field")}><option value="">All</option>{filters.data?.fields.map((c) => <option key={c.name}>{c.name}</option>)}</select></Field>
        {f.kind === "company" && <Field label="Company name"><input required className={input} value={f.employer} maxLength={100} onChange={set("employer")} /></Field>}
        <Field label="Format"><select className={input} value={f.format} onChange={set("format")}><option value="md">Markdown</option><option value="csv">CSV</option><option value="xlsx">Excel</option><option value="pdf">PDF</option></select></Field>
        <div className="flex items-end"><button className={btn} disabled={busy}>{busy ? "Building…" : "Build and download"}</button></div></form>
        <Err e={err} />{ok && <p className="mt-2 text-[13px]" role="status">{ok}</p>}
        <p className="mt-3 text-[12px] text-soft">PDF tables show the first 80 rows and Latin letters only (the CSV and Excel files keep everything). Cells that begin with = + - or @ are made safe so spreadsheets cannot run them.</p></Card>
    </>
  );
}
export default function Page() { return <Gate need="researcher"><Inner /></Gate>; }
