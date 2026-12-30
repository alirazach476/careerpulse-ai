"use client";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Donut } from "@/components/charts";
import { Heading } from "@/components/shell";
import { Bars, Load, Panel, Tile } from "@/components/ui";
import { Activity, Boxes, Database, Gauge } from "lucide-react";
import { btn2, call, Card, Err, Gate, Json, useGet, input } from "@/lib/app";

const TABS: [string, string][] = [["dashboard", "Dashboard"], ["pipelines", "Pipelines"], ["models", "Models"], ["ai-monitoring", "AI monitoring"], ["data-quality", "Data quality"], ["users", "Users"], ["audit", "Audit log"], ["config", "Configuration"], ["skill-taxonomy", "Skill list"]];
type U = { user_id: number; email: string; role: string; disabled: boolean; email_verified: boolean };
function Users() {
  const qc = useQueryClient(), q = useGet<{ items: U[] }>("admin/users"), [err, setErr] = useState<unknown>();
  const patch = async (id: number, b: object) => { setErr(undefined); try { await call("PATCH", `admin/users/${id}`, b); qc.invalidateQueries({ queryKey: ["g"] }); } catch (x) { setErr(x); } };
  return <Card><Err e={err ?? q.error} /><table className="w-full text-[13px]"><thead><tr className="text-left text-soft"><th>Email</th><th>Role</th><th>Status</th></tr></thead><tbody>{q.data?.items.map((u) => <tr key={u.user_id} className="border-t border-line/60"><td className="py-1">{u.email}</td>
    <td><select aria-label={`Role of ${u.email}`} className={`${input} !w-36`} value={u.role} onChange={(e) => patch(u.user_id, { role: e.target.value })}>{["candidate", "researcher", "administrator"].map((r) => <option key={r}>{r}</option>)}</select></td>
    <td><button className={btn2} onClick={() => patch(u.user_id, { disabled: !u.disabled })}>{u.disabled ? "Enable" : "Disable"}</button></td></tr>)}</tbody></table></Card>;
}
type Pipes = { sources: { permission_status: string }[]; dbt: { statuses: Record<string, number>; models_and_tests: number; generated_at: string | null }; datasets: unknown[] };
type Mods = { registered: { name: string; version: string; metrics?: Record<string, number>; error?: string }[]; latency: Record<string, { requests: number; median_ms: number; p95_ms?: number; errors_5xx: number }> };
type Mon = { live_requests: { since_start_seconds: number; requests_kept: number; groups: Record<string, { requests: number; errors_5xx: number; client_errors_4xx: number; median_ms: number }> }; tokens_and_cost: { cost_usd: number } };
function Dashboard() {
  const p = useGet<Pipes>("admin/pipelines"), m = useGet<Mods>("admin/models"), a = useGet<Mon>("admin/ai-monitoring");
  return (
    <div className="space-y-5">
      <Load q={p}>{(d) => { const st = Object.entries(d.dbt.statuses ?? {}).map(([name, value]) => ({ name, value })), perm = Object.entries(d.sources.reduce<Record<string, number>>((x, s) => ({ ...x, [s.permission_status]: (x[s.permission_status] ?? 0) + 1 }), {})).map(([name, value]) => ({ name, value }));
        return <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4"><Tile icon={Database} label="Registered sources" value={String(d.sources.length)} note={`${perm.map((x) => `${x.value} ${x.name}`).join(", ")}`} /><Tile icon={Boxes} label="dbt models and tests" value={String(d.dbt.models_and_tests)} note={d.dbt.generated_at ? `run ${new Date(d.dbt.generated_at).toLocaleDateString("en-GB")}` : "no run found"} />
            <Tile icon={Gauge} label="Registered model versions" value={m.data ? String(m.data.registered.filter((x) => !x.error).length) : "…"} /><Tile icon={Activity} label="Requests since API start" value={a.data ? String(a.data.live_requests.requests_kept) : "…"} note={a.data ? `language model cost: $${a.data.tokens_and_cost.cost_usd}` : undefined} /></div>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <Panel title="Pipeline checks (dbt)" note="Result of the last dbt run" columns={[{ key: "name", label: "Status" }, { key: "value", label: "Count", right: true }]} rows={st}><Donut label="dbt results by status" items={st} height={220} /></Panel>
            <Panel title="Source permissions" note="Only approved sources are collected" columns={[{ key: "name", label: "Status" }, { key: "value", label: "Sources", right: true }]} rows={perm}><Donut label="Sources by permission status" items={perm} height={220} /></Panel>
          </div></>; }}</Load>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        {a.data && <Panel title="Live request latency" note="Median time per kind of request since the API started" columns={[{ key: "name", label: "Group" }, { key: "median_ms", label: "Median ms", right: true }, { key: "requests", label: "Requests", right: true }, { key: "errors_5xx", label: "Server errors", right: true }]}
          rows={Object.entries(a.data.live_requests.groups).map(([name, g]) => ({ name, ...g }))}><Bars items={Object.entries(a.data.live_requests.groups).map(([name, g]) => ({ name, value: g.median_ms, hint: `${g.requests} requests, ${g.errors_5xx} server errors` }))} format={(v) => `${v} ms`} /></Panel>}
        {m.data && m.data.registered.some((x) => x.metrics) && <Panel title="Model metrics" note="As logged by each training run" columns={[{ key: "name", label: "Model" }, { key: "version", label: "Version" }]} rows={m.data.registered.filter((x) => !x.error).map((x) => ({ ...x }))}>
          <ul className="space-y-2 text-[13px]">{m.data.registered.filter((x) => x.metrics).map((x) => <li key={`${x.name}${x.version}`}><p className="font-medium">{x.name} <span className="text-soft">v{x.version}</span></p><p className="num text-soft">{Object.entries(x.metrics!).slice(0, 6).map(([k, v]) => `${k} ${v}`).join(" · ")}</p></li>)}</ul></Panel>}
      </div>
    </div>
  );
}
function Inner() {
  const [tab, setTab] = useState("dashboard"), q = useGet<unknown>(tab === "users" || tab === "dashboard" ? null : `admin/${tab}`);
  return (
    <>
      <Heading title="Monitoring and administration" text="Pipelines, models, data quality, users and the audit log. Secrets are never shown; settings show only 'set' or 'not set'." filters={false} />
      <div role="tablist" className="mb-4 flex flex-wrap gap-1">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={`rounded-lg px-3 py-1.5 text-[13px] ${tab === k ? "bg-s1 text-white" : "border border-line bg-card hover:bg-hover"}`} onClick={() => setTab(k)}>{l}</button>)}</div>
      {tab === "dashboard" ? <Dashboard /> : tab === "users" ? <Users /> : q.isLoading ? <div className="h-40 animate-pulse card" /> : q.error ? <Err e={q.error} /> : <Card><Json v={q.data} /></Card>}
    </>
  );
}
export default function Page() { return <Gate need="administrator"><Inner /></Gate>; }
