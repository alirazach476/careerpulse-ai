"use client";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { DataTable } from "@/components/table";
import { ApiError } from "@/lib/api";

export type Me = { signed_in: boolean; role: string; email?: string; email_verified?: boolean; csrf_token?: string };
let csrf = "";

function message(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return `${detail[0].loc?.slice(-1)[0] ?? "input"}: ${detail[0].msg}`;
  if (status === 429) return "Too many requests. Wait a moment and try again.";
  return `The service did not answer (${status}).`;
}

/** every call to the API: same site (cookies travel on their own), the CSRF token on changes, plain error messages */
export async function call<T>(method: string, path: string, body?: unknown, form?: FormData): Promise<T> {
  const headers: Record<string, string> = {};
  if (method !== "GET" && csrf) headers["X-CSRF-Token"] = csrf;
  if (body !== undefined) headers["content-type"] = "application/json";
  let r: Response;
  try { r = await fetch(`/api/v1/${path}`, { method, headers, body: form ?? (body !== undefined ? JSON.stringify(body) : undefined) }); }
  catch { throw new ApiError("The service cannot be reached."); }
  if (!r.ok) throw new ApiError(message(await r.json().then((x) => x.detail, () => null), r.status));
  const type = r.headers.get("content-type") ?? "";
  if (type.includes("json")) { const j = await r.json(); if (j && typeof j.csrf_token === "string") csrf = j.csrf_token; return j as T; }   // login answers with the token for the next change
  return (await r.text()) as unknown as T;
}

export function useMe() {
  const q = useQuery<Me, ApiError>({ queryKey: ["me"], queryFn: () => call<Me>("GET", "auth/me"), staleTime: 60_000 });
  useEffect(() => { csrf = q.data?.csrf_token ?? ""; }, [q.data]);
  return q;
}
export function useRefreshMe() { const c = useQueryClient(); return () => c.invalidateQueries({ queryKey: ["me"] }); }

export function useGet<T>(path: string | null, enabled = true) {
  return useQuery<T, ApiError>({ queryKey: ["g", path], queryFn: () => call<T>("GET", path as string), enabled: enabled && !!path, staleTime: 30_000 });
}

export const ROLES: Record<string, number> = { guest: 0, candidate: 1, researcher: 2, administrator: 3 };

/** shows the page only to a role that may use it; others get a plain explanation and a way forward */
export function Gate({ need, children, guest = false }: { need: "candidate" | "researcher" | "administrator"; children: ReactNode; guest?: boolean }) {
  const me = useMe(), refresh = useRefreshMe(), [failed, setFailed] = useState<string>(), started = useRef(false);
  const role = me.data?.role ?? "guest";
  // pages marked `guest` start a private session on their own, so no sign-in is needed
  useEffect(() => {
    if (!guest || me.isLoading || role !== "guest" || started.current) return;
    started.current = true;
    call<{ csrf_token?: string }>("POST", "auth/guest").then(() => refresh(), (e: Error) => setFailed(e.message));
  }, [guest, me.isLoading, role, refresh]);
  if (me.isLoading || (guest && role === "guest" && !failed)) return <p aria-busy="true" className="text-soft">{guest ? "Preparing a private session…" : "Checking your sign-in…"}</p>;
  if (ROLES[role] >= ROLES[need]) return <>{guest && me.data?.email?.endsWith("@guest.invalid") && <p className="mb-4 max-w-3xl rounded-lg bg-hover px-3 py-2 text-[13px] text-soft">No account needed. What you add here is kept in a private session tied to this browser. It is encrypted, only this browser can open it, and you can delete it on this page at any time.</p>}{children}</>;
  if (failed) return <p role="alert" className="max-w-xl card p-6">A private session could not be started: {failed}</p>;
  return (
    <div className="max-w-xl card p-6">
      <h2 className="font-semibold">{role === "guest" ? "Sign in to use this page" : "Your account cannot open this page"}</h2>
      <p className="mt-1 text-soft">{role === "guest" ? "Your resume, saved jobs and applications belong to your account, so this page needs you to sign in." : `This page is for ${need}s. Your account is a ${role} account.`}</p>
      {role === "guest" && <p className="mt-4 flex gap-2"><Link href="/login" className={btn}>Sign in</Link><Link href="/register" className={btn2}>Create an account</Link></p>}
    </div>
  );
}

export const btn = "inline-flex h-9 items-center justify-center gap-2 rounded-lg bg-s1 px-3.5 text-[13px] font-medium text-white dark:text-slate-950 hover:opacity-90 disabled:opacity-50";
export const btn2 = "inline-flex h-9 items-center justify-center gap-2 rounded-lg border border-line bg-card px-3.5 text-[13px] font-medium hover:bg-hover disabled:opacity-50";
export const input = "h-9 w-full min-w-0 rounded-lg border border-line bg-card px-2.5 text-[13px] text-ink";

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return <label className="block text-[13px]"><span className="mb-1 block font-medium">{label}</span>{children}{hint && <span className="mt-1 block text-xs text-soft">{hint}</span>}</label>;
}

export function Card({ title, children, note, className = "" }: { title?: string; children: ReactNode; note?: string; className?: string }) {
  return <section className={`card min-w-0 p-5 ${className}`}>{title && <h2 className="font-semibold">{title}</h2>}{note && <p className="mt-0.5 text-[13px] text-soft">{note}</p>}<div className={title ? "mt-3" : ""}>{children}</div></section>;
}

export function Err({ e }: { e: unknown }) {
  return e ? <p role="alert" className="rounded-lg border border-line bg-card px-3 py-2 text-[13px]" style={{ borderColor: "var(--warn-line)", background: "var(--warn-bg)", color: "var(--warn-ink)" }}>{(e as Error).message}</p> : null;
}

export function Pill({ children, tone = "plain" }: { children: ReactNode; tone?: "plain" | "good" | "warn" | "bad" }) {
  const c = { plain: "bg-hover text-soft", good: "bg-green-600/15 text-green-800 dark:text-green-300", warn: "bg-amber-500/15 text-amber-900 dark:text-amber-300", bad: "bg-red-500/15 text-red-800 dark:text-red-300" }[tone];
  return <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs ${c}`}>{children}</span>;
}

export const day = (iso?: string | null) => (iso ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "–");

export function download(name: string, text: string | Blob, type = "text/plain") {
  const a = document.createElement("a"); a.href = URL.createObjectURL(text instanceof Blob ? text : new Blob([text], { type })); a.download = name; a.click(); URL.revokeObjectURL(a.href);
}

/** POST that returns a file (reports) */
export async function callBlob(path: string, body: unknown): Promise<Blob> {
  const r = await fetch(`/api/v1/${path}`, { method: "POST", headers: { "content-type": "application/json", "X-CSRF-Token": csrf }, body: JSON.stringify(body) });
  if (!r.ok) throw new ApiError(message(await r.json().then((x) => x.detail, () => null), r.status));
  return r.blob();
}

/** POST that answers with server-sent events; onEvent is called for each one */
export async function callStream(path: string, body: unknown, onEvent: (name: string, data: Record<string, unknown>) => void): Promise<void> {
  const r = await fetch(`/api/v1/${path}`, { method: "POST", headers: { "content-type": "application/json", "X-CSRF-Token": csrf }, body: JSON.stringify(body) });
  if (!r.ok || !r.body) throw new ApiError(message(await r.json().then((x) => x.detail, () => null), r.status));
  const rd = r.body.getReader(), dec = new TextDecoder(); let buf = "";
  for (;;) {
    const { done, value } = await rd.read(); if (done) break;
    buf += dec.decode(value, { stream: true });
    let i: number;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const block = buf.slice(0, i); buf = buf.slice(i + 2);
      const name = /^event: (.*)$/m.exec(block)?.[1], data = /^data: (.*)$/m.exec(block)?.[1];
      if (name && data) { try { onEvent(name, JSON.parse(data)); } catch { /* ignore a broken chunk */ } }
    }
  }
}

/** plain, safe view of any JSON: used for admin and methodology data */
export function Json({ v, depth = 0 }: { v: unknown; depth?: number }): ReactNode {
  if (v == null) return <span className="text-soft">none</span>;
  if (typeof v === "number") return <span className="num">{Number.isInteger(v) ? v.toLocaleString("en-US") : String(Math.round(v * 1000) / 1000)}</span>;
  if (typeof v === "boolean") return <span>{v ? "yes" : "no"}</span>;
  if (typeof v === "string") return <span>{v}</span>;
  if (Array.isArray(v)) {
    if (!v.length) return <span className="text-soft">empty</span>;
    if (v.every((x) => x == null || typeof x !== "object")) return <span>{v.join(", ")}</span>;
    const cols = [...new Set(v.flatMap((r) => (r && typeof r === "object" ? Object.keys(r) : [])))].slice(0, 9);
    return <DataTable rows={v as Record<string, unknown>[]} cols={cols} render={(x) => (depth > 2 ? String(x ?? "") : <Json v={x} depth={depth + 1} />)} />;
  }
  return <dl className="grid grid-cols-[minmax(8rem,14rem)_1fr] gap-x-3 gap-y-1 text-[13px]">{Object.entries(v as object).map(([k, x]) => <div key={k} className="contents"><dt className="text-soft">{k.replace(/_/g, " ")}</dt><dd className="min-w-0">{depth > 3 ? String(x) : <Json v={x} depth={depth + 1} />}</dd></div>)}</dl>;
}
