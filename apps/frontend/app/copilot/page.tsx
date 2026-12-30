"use client";
import { Download, Send } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Heading } from "@/components/shell";
import { Bars } from "@/components/ui";
import { btn, btn2, call, callStream, download, Err, input, Pill, useGet, useMe } from "@/lib/app";

type Claim = { text?: string; claim?: string; evidence_id?: string };
type Fin = { run_id: string; status: string; answer: string; claims?: Claim[]; flags?: string[]; limits?: string[]; issues?: string[]; plan?: string[]; agents_run?: string[]; tool_calls?: number; seconds?: number; pending_action?: Record<string, unknown>;
  artifacts?: { chart?: { title?: string; rows?: { label: string; value: number }[] }; report_markdown?: string }; evidence?: Record<string, { tool?: string; sample_size?: number; limits?: string[] }> };
type Turn = { q: string; steps: string[]; plan?: string[]; fin?: Fin; error?: string; busy: boolean };
const SUGGEST = ["Which skills are asked for most in data analyst ads in the United States?", "Compare Python and R in the ads we hold.", "Which countries do we have the most ads for?", "What am I missing for data jobs in the United States? (choose a resume)", "Write a short report on the skills market in Canada."];

/** Turns the plain answer text into a lead sentence, a short list (with bars when a share is given) and a small note on the sample. The words are not changed. */
function Answer({ text }: { text: string }) {
  const split = text.indexOf(": "), body = split > 0 ? text.slice(split + 2) : "";
  const tail = body.search(/\.\s+(?=[A-Z])/), list = tail > 0 ? body.slice(0, tail) : body.replace(/\.$/, ""), rest = tail > 0 ? body.slice(tail + 1).trim() : "";
  const items = list.split(/;\s+/).map((x) => x.match(/^(.+?)\s*\((.+)\)\s*$/)).filter((m): m is RegExpMatchArray => !!m);
  if (split <= 0 || items.length < 3 || items.length < list.split(/;\s+/).length) {
    const parts = text.split(/\n{2,}|(?<=[.!?])\s+(?=[A-Z])/).filter(Boolean);
    return <div className="space-y-1.5 leading-relaxed">{parts.map((x, i) => <p key={i} className="whitespace-pre-line">{x}</p>)}</div>;
  }
  const num = (v: string) => { const m = v.match(/([\d.,]+)\s*%/); return m ? parseFloat(m[1].replace(/,/g, "")) : null; };
  const top = Math.max(...items.map((m) => num(m[2]) ?? 0), 1e-9);
  return (
    <div>
      <p className="font-medium leading-snug">{text.slice(0, split).replace(/^[-•*]\s+/, "")}</p>
      <ol className="mt-2.5 space-y-1.5">{items.map((m, i) => { const v = num(m[2]); return (
        <li key={i} className="grid grid-cols-[1.25rem_minmax(0,1fr)] items-center gap-x-2">
          <span className="num text-xs text-soft">{i + 1}</span>
          <div><div className="flex items-baseline justify-between gap-3"><span>{m[1]}</span><span className="num shrink-0 text-xs text-soft">{m[2]}</span></div>
            {v != null && <div className="mt-0.5 h-1.5 overflow-hidden rounded-full bg-hover" aria-hidden><div className="h-full rounded-full bg-s1" style={{ width: `${(v / top) * 100}%` }} /></div>}</div>
        </li>); })}</ol>
      {rest && <p className="mt-3 rounded-lg bg-hover px-2.5 py-1.5 text-xs text-soft">{rest}</p>}
    </div>
  );
}

export default function Page() {
  const me = useMe(), resumes = useGet<{ resumes: { resume_id: number; filename: string }[] }>(me.data?.signed_in ? "resumes" : null);
  const [turns, setTurns] = useState<Turn[]>([]), [q, setQ] = useState(""), [rid, setRid] = useState(""), [busy, setBusy] = useState(false), end = useRef<HTMLDivElement>(null);
  useEffect(() => { try { const s = sessionStorage.getItem("cp_chat"); if (s) setTurns(JSON.parse(s)); } catch { /* none */ } }, []);
  useEffect(() => { sessionStorage.setItem("cp_chat", JSON.stringify(turns.filter((t) => !t.busy).slice(-12))); end.current?.scrollIntoView({ block: "end" }); }, [turns]);
  const upd = (i: number, f: (t: Turn) => Turn) => setTurns((ts) => ts.map((t, k) => (k === i ? f(t) : t)));
  const ask = async (text: string) => {
    if (text.trim().length < 3 || busy) return;
    const i = turns.length; setBusy(true); setQ(""); setTurns((ts) => [...ts, { q: text, steps: [], busy: true }]);
    try {
      await callStream("assistant/chat", { message: text, resume_id: rid ? Number(rid) : null }, (name, d) => {
        if (name === "plan") upd(i, (t) => ({ ...t, plan: d.plan as string[] }));
        else if (name === "step") upd(i, (t) => ({ ...t, steps: [...t.steps, String(d.agent)] }));
        else if (name === "final" || name === "approval") upd(i, (t) => ({ ...t, fin: name === "final" ? (d as unknown as Fin) : ({ run_id: String(d.run_id), status: "waiting_for_approval", answer: "Waiting for your approval. Nothing has been done.", pending_action: d.pending_action as Record<string, unknown> }) }));
        else if (name === "error") upd(i, (t) => ({ ...t, error: String(d.message) }));
      });
    } catch (x) { upd(i, (t) => ({ ...t, error: (x as Error).message })); } finally { upd(i, (t) => ({ ...t, busy: false })); setBusy(false); }
  };
  const decide = async (i: number, run_id: string, approve: boolean) => { try { const f = await call<Fin>("POST", `agent/${run_id}/decision`, { approve }); upd(i, (t) => ({ ...t, fin: f })); } catch (x) { upd(i, (t) => ({ ...t, error: (x as Error).message })); } };
  return (
    <>
      <Heading title="Career Copilot" text="Ask about the job market in our data. Every number comes from a database query, and each answer lists its evidence. No language model is connected, so it can say 'I cannot answer that'." filters={false} />
      <div className="mb-3 flex flex-wrap items-center gap-2 text-[13px]">
        {me.data?.signed_in ? <label className="flex items-center gap-2">Use my resume <select className={`${input} !w-56`} value={rid} onChange={(e) => setRid(e.target.value)}><option value="">No resume</option>{resumes.data?.resumes.map((r) => <option key={r.resume_id} value={r.resume_id}>{r.filename}</option>)}</select></label> : <span className="text-soft">Sign in to let it use your resume.</span>}
        <button className={btn2} onClick={() => setTurns([])}>Clear chat</button>
      </div>
      <div className="min-h-64 space-y-4 card p-4" aria-live="polite">
        {!turns.length && <div><p className="mb-2 text-[13px] text-soft">Try one of these:</p><ul className="space-y-1">{SUGGEST.map((s) => <li key={s}><button className="text-left text-[13px] underline" onClick={() => ask(s)}>{s}</button></li>)}</ul></div>}
        {turns.map((t, i) => (
          <div key={i} className="space-y-2">
            <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-[var(--s1)] px-3.5 py-2 text-[13px] text-white dark:text-slate-950">{t.q}</p>
            <div className="max-w-[95%] rounded-2xl rounded-bl-md border border-line bg-card px-3.5 py-2.5 text-[13px] shadow-[var(--shadow)]">
              {t.busy && <p className="text-soft">Working: {t.plan?.length ? `plan ${t.plan.join(", ")}; ` : ""}{t.steps.length ? `done ${t.steps.join(", ")}` : "starting"}…</p>}
              {t.error && <p role="alert" className="text-bad">{t.error}</p>}
              {t.fin && <>
                <Answer text={t.fin.answer} />
                {t.fin.claims?.some((c) => c.evidence_id) && <p className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-soft">Sources:{[...new Set(t.fin.claims.map((c) => c.evidence_id).filter(Boolean))].map((id, n) => { const e = t.fin?.evidence?.[id as string]; return <span key={id} title={`${e?.tool ?? "database query"}${e?.sample_size ? `, sample of ${e.sample_size.toLocaleString("en-US")}` : ""}`} className="inline-flex items-center gap-1 rounded-full border border-line bg-hover px-2 py-0.5 text-ink"><span className="grid size-4 place-items-center rounded-full bg-wash text-[10px] font-semibold text-accent">{n + 1}</span>{e?.tool ?? id}{e?.sample_size ? <span className="num text-soft"> · {e.sample_size.toLocaleString("en-US")}</span> : null}</span>; })}</p>}
                {t.fin.pending_action && <div className="mt-2 rounded-lg border border-line p-2"><p className="font-medium">Approval needed</p><pre className="whitespace-pre-wrap text-[12px] text-soft">{JSON.stringify(t.fin.pending_action, null, 1)}</pre>
                  <span className="mt-2 flex gap-2"><button className={btn} onClick={() => decide(i, t.fin!.run_id, true)}>Approve</button><button className={btn2} onClick={() => decide(i, t.fin!.run_id, false)}>Decline</button></span></div>}
                {t.fin.artifacts?.chart?.rows && <div className="mt-3"><p className="mb-1 font-medium">{t.fin.artifacts.chart.title}</p><Bars items={t.fin.artifacts.chart.rows.map((r) => ({ name: r.label, value: r.value }))} format={(v) => `${v}%`} /></div>}
                {t.fin.artifacts?.report_markdown && <button className={`${btn2} mt-2`} onClick={() => download("report.md", t.fin!.artifacts!.report_markdown!, "text/markdown")}><Download size={14} aria-hidden />Download report (.md)</button>}
                {(t.fin.limits?.length || t.fin.flags?.length || t.fin.issues?.length) ? <ul className="mt-2 list-disc pl-5 text-[12px] text-soft">{[...(t.fin.limits ?? []), ...(t.fin.flags ?? []), ...(t.fin.issues ?? [])].map((x) => <li key={x}>{x}</li>)}</ul> : null}
                <details className="mt-2 text-[12px]"><summary className="cursor-pointer text-soft">How this was made</summary>
                  <p className="mt-1">Agents: {t.fin.agents_run?.join(", ") || "none"} · tool calls: {t.fin.tool_calls ?? 0} · {t.fin.seconds ?? "?"} s · <Pill>no language model, cost 0</Pill></p>
                  {t.fin.claims?.length ? <ul className="mt-1 list-disc pl-5">{t.fin.claims.map((c, k) => <li key={k}>{c.text ?? c.claim} {c.evidence_id && <span className="text-soft">[{c.evidence_id}{t.fin?.evidence?.[c.evidence_id]?.sample_size ? `, sample ${t.fin.evidence[c.evidence_id].sample_size}` : ""}]</span>}</li>)}</ul> : null}</details>
              </>}
            </div>
          </div>))}
        <div ref={end} />
      </div>
      <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); ask(q); }}><label className="sr-only" htmlFor="q">Your question</label><input id="q" className={input} value={q} maxLength={600} onChange={(e) => setQ(e.target.value)} placeholder="Ask about skills, pay, places, employers…" /><button className={btn} disabled={busy}><Send size={14} aria-hidden />Ask</button></form>
      <p className="mt-2 text-[12px] text-soft">It reads steps as they finish (plan, then each agent), not word by word, because no text is generated. It never applies to jobs or sends anything for you.</p>
    </>
  );
}
