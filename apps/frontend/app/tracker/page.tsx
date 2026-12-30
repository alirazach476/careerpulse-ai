"use client";
import { Trash2 } from "lucide-react";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Heading } from "@/components/shell";
import { btn, btn2, call, Card, day, Err, Field, Gate, input, Pill, useGet } from "@/lib/app";

const ST = ["saved", "applied", "interview", "offer", "rejected", "withdrawn"];
type A = { application_id: number; ad_key: number | null; title: string; employer: string | null; url: string | null; status: string; applied_on: string | null; interview_on: string | null; follow_up_on: string | null; notes: string | null };
type D = { items: A[]; funnel: Record<string, number>; follow_ups_due: A[]; note: string };
function Inner() {
  const qc = useQueryClient(), q = useGet<D>("me/applications"), saved = useGet<{ items: { ad_key: number; title: string; employer: string }[] }>("me/saved-jobs");
  const [f, setF] = useState({ title: "", employer: "", url: "", status: "saved", follow_up_on: "", notes: "" }), [err, setErr] = useState<unknown>();
  const reload = () => qc.invalidateQueries({ queryKey: ["g"] });
  const body = (a: Partial<A>) => ({ ad_key: a.ad_key ?? null, title: a.title, employer: a.employer || null, url: a.url || null, status: a.status, applied_on: a.applied_on || null, interview_on: a.interview_on || null, follow_up_on: a.follow_up_on || null, notes: a.notes || null });
  const add = async (e: React.FormEvent) => { e.preventDefault(); setErr(undefined); try { await call("POST", "me/applications", body({ ...f, applied_on: f.status === "applied" ? new Date().toISOString().slice(0, 10) : null } as Partial<A>)); setF({ title: "", employer: "", url: "", status: "saved", follow_up_on: "", notes: "" }); reload(); } catch (x) { setErr(x); } };
  const move = async (a: A, status: string) => { try { await call("PUT", `me/applications/${a.application_id}`, body({ ...a, status, applied_on: status === "applied" && !a.applied_on ? new Date().toISOString().slice(0, 10) : a.applied_on })); reload(); } catch (x) { setErr(x); } };
  const del = async (id: number) => { if (confirm("Remove this entry?")) { await call("DELETE", `me/applications/${id}`); reload(); } };
  const d = q.data;
  return (
    <>
      <Heading title="Application tracker" text="Your own notes on jobs you are following. The platform never applies for you and cannot see employer replies." filters={false} />
      <Err e={err ?? q.error} />
      {d && <div className="mb-4 grid grid-cols-3 gap-2 sm:grid-cols-6">{ST.map((s) => <div key={s} className="card p-3 text-center"><p className="num text-xl font-semibold">{d.funnel[s] ?? 0}</p><p className="text-[12px] text-soft">{s}</p></div>)}</div>}
      {d?.follow_ups_due.length ? <Card title="Follow-ups due" className="mb-4"><ul className="text-[13px]">{d.follow_ups_due.map((a) => <li key={a.application_id}>{a.title} at {a.employer ?? "?"}: due {day(a.follow_up_on)}</li>)}</ul></Card> : null}
      <Card title="Add an entry" className="mb-4"><form onSubmit={add} className="grid gap-3 sm:grid-cols-3">
        <Field label="Job title"><input required minLength={2} maxLength={200} className={input} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} list="savedjobs" /></Field><datalist id="savedjobs">{saved.data?.items.map((s) => <option key={s.ad_key} value={s.title} />)}</datalist>
        <Field label="Employer"><input className={input} maxLength={200} value={f.employer} onChange={(e) => setF({ ...f, employer: e.target.value })} /></Field>
        <Field label="Link"><input className={input} type="url" maxLength={1000} value={f.url} onChange={(e) => setF({ ...f, url: e.target.value })} placeholder="https://" /></Field>
        <Field label="Status"><select className={input} value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>{ST.map((s) => <option key={s}>{s}</option>)}</select></Field>
        <Field label="Follow up on"><input className={input} type="date" value={f.follow_up_on} onChange={(e) => setF({ ...f, follow_up_on: e.target.value })} /></Field>
        <Field label="Notes"><input className={input} maxLength={2000} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
        <div><button className={btn}>Add</button></div></form></Card>
      {!d?.items.length ? <p className="card p-8 text-center text-soft">Nothing tracked yet.</p> :
        <ul className="space-y-2">{d.items.map((a) => <li key={a.application_id} className="flex flex-wrap items-center justify-between gap-2 card p-3"><div className="min-w-0"><p className="font-medium">{a.url ? <a className="underline" href={a.url} target="_blank" rel="noopener noreferrer">{a.title}</a> : a.title}</p><p className="text-[12px] text-soft">{a.employer ?? "employer not entered"}{a.applied_on ? ` · applied ${day(a.applied_on)}` : ""}{a.follow_up_on ? ` · follow up ${day(a.follow_up_on)}` : ""}{a.notes ? ` · ${a.notes}` : ""}</p></div>
          <span className="flex items-center gap-2"><Pill>{a.status}</Pill><select aria-label={`Move ${a.title}`} className={`${input} !w-32`} value={a.status} onChange={(e) => move(a, e.target.value)}>{ST.map((s) => <option key={s}>{s}</option>)}</select><button aria-label={`Remove ${a.title}`} className={btn2} onClick={() => del(a.application_id)}><Trash2 size={14} /></button></span></li>)}</ul>}
      <p className="mt-3 text-[12px] text-soft">{d?.note}</p>
    </>
  );
}
export default function Page() { return <Gate need="candidate"><Inner /></Gate>; }
