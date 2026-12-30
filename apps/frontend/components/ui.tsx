"use client";
import { ChartColumn, Download, Info, SearchX, Table2, TriangleAlert, type LucideIcon } from "lucide-react";
import { type ReactNode, useState } from "react";
import type { ApiError } from "@/lib/api";

export type Column = { key: string; label: string; right?: boolean; format?: (v: never) => string };
export type Row = Record<string, unknown>;

const show = (c: Column, v: unknown) => (v == null ? "–" : c.format ? c.format(v as never) : String(v));

export function DataTable({ columns, rows }: { columns: Column[]; rows: Row[] }) {
  return (
    <div className="max-h-[440px] overflow-auto" tabIndex={0} role="region" aria-label="Table, scrollable">
      <table className="w-full text-[13px]">
        <thead className="sticky top-0 bg-card text-left text-soft">
          <tr>{columns.map((c) => <th key={c.key} scope="col" className={`border-b border-line py-2 pr-4 font-medium ${c.right ? "text-right" : ""}`}>{c.label}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line/60 last:border-0">
              {columns.map((c) => <td key={c.key} className={`py-1.5 pr-4 align-top ${c.right ? "num whitespace-nowrap text-right" : ""}`}>{show(c, r[c.key])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function save(name: string, columns: Column[], rows: Row[]) {
  // a leading = + - @ would run as a formula in Excel
  const cell = (v: unknown) => { const s = v == null ? "" : String(v); return `"${(typeof v === "string" && /^[=+\-@]/.test(s) ? `'${s}` : s).replaceAll('"', '""')}"`; };
  const csv = [columns.map((c) => cell(c.label)), ...rows.map((r) => columns.map((c) => cell(r[c.key])))].map((r) => r.join(",")).join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + csv], { type: "text/csv" }));
  a.download = `${name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}

/** a card with a chart, the same numbers as a table, and a download */
export function Panel({ title, note, children, columns, rows, className = "" }: { title: string; note?: string; children: ReactNode; columns: Column[]; rows: Row[]; className?: string }) {
  const [table, setTable] = useState(false);
  return (
    <section className={`card rise min-w-0 p-5 ${className}`}>
      <header className="mb-4 flex items-start justify-between gap-3">
        <div><h2 className="font-semibold">{title}</h2>{note && <p className="mt-0.5 text-[13px] text-soft">{note}</p>}</div>
        <div className="flex shrink-0 gap-1 text-soft">
          <button type="button" onClick={() => setTable(!table)} aria-pressed={table} aria-label={table ? `Show ${title} as a chart` : `Show ${title} as a table`} title={table ? "Show chart" : "Show table"} className="rounded-md p-1.5 hover:bg-hover hover:text-ink">
            {table ? <ChartColumn size={16} /> : <Table2 size={16} />}
          </button>
          <button type="button" onClick={() => save(title, columns, rows)} aria-label={`Download ${title} as CSV`} title="Download CSV" className="rounded-md p-1.5 hover:bg-hover hover:text-ink"><Download size={16} /></button>
        </div>
      </header>
      {rows.length === 0 ? <Empty /> : table ? <DataTable columns={columns} rows={rows} /> : children}
    </section>
  );
}

export function Bars({ items, format, max, onPick, pickLabel }: { items: { name: string; value: number; hint?: string }[]; format: (n: number) => string; max?: number; onPick?: (name: string) => void; pickLabel?: string }) {
  const top = max ?? Math.max(...items.map((i) => i.value), 1e-9);
  return (
    <ul className="space-y-1">
      {items.map((i) => {
        const inside = (
          <>
            <span className="w-[42%] max-w-52 shrink-0 truncate text-left text-[13px]" title={i.name}>{i.name}</span>
            <span className="flex min-w-0 flex-1 items-center gap-2">
              <span className="h-3.5 rounded-r bg-s1 transition-[width] duration-300" style={{ width: `calc((100% - 4rem) * ${i.value / top})`, minWidth: 2 }} />
              <span className="num shrink-0 text-xs text-soft">{format(i.value)}</span>
            </span>
          </>
        );
        const cls = "flex w-full items-center gap-3 rounded-md px-1.5 py-1 hover:bg-hover";
        const title = `${i.name}: ${format(i.value)}${i.hint ? `, ${i.hint}` : ""}`;
        return <li key={i.name}>{onPick ? <button type="button" className={cls} title={title} onClick={() => onPick(i.name)}>{inside}<span className="sr-only">. {pickLabel ?? "Filter by this"}</span></button> : <div className={cls} title={title}>{inside}</div>}</li>;
      })}
    </ul>
  );
}

/** middle value (dot) with a range (line) on one shared scale */
export function Ranges({ items, format, zero }: { items: { name: string; low: number; mid: number; high: number; hint?: string; faint?: boolean }[]; format: (n: number) => string; zero?: boolean }) {
  const lo = Math.min(...items.map((i) => i.low), zero ? 0 : Infinity), hi = Math.max(...items.map((i) => i.high), zero ? 0 : -Infinity);
  const pad = (hi - lo) * 0.03 || 1, x = (v: number) => `${((v - lo + pad) / (hi - lo + 2 * pad)) * 100}%`;
  return (
    <div>
      <ul className="space-y-0.5">
        {items.map((i) => (
          <li key={i.name} title={`${i.name}: ${format(i.mid)} (${format(i.low)} to ${format(i.high)})${i.hint ? `, ${i.hint}` : ""}`} className="flex items-center gap-3 rounded-md px-1.5 py-1 hover:bg-hover">
            <span className="w-[34%] max-w-52 shrink-0 truncate text-[13px]">{i.name}</span>
            <span className="relative h-4 flex-1">
              {zero && <span className="absolute inset-y-[-4px] w-px bg-soft/50" style={{ left: x(0) }} />}
              <span className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded bg-s1" style={{ left: x(i.low), right: `calc(100% - ${x(i.high)})`, opacity: i.faint ? 0.3 : 0.55 }} />
              <span className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-card bg-s1" style={{ left: x(i.mid), opacity: i.faint ? 0.45 : 1 }} />
            </span>
            <span className="num w-16 shrink-0 text-right text-xs text-soft">{format(i.mid)}</span>
          </li>
        ))}
      </ul>
      <div className="mt-1 flex gap-3 px-1.5 text-xs text-soft"><span className="w-[34%] max-w-52 shrink-0" /><span className="num flex flex-1 justify-between"><span>{format(lo)}</span><span>{format(hi)}</span></span><span className="w-16 shrink-0" /></div>
    </div>
  );
}

/** a headline number; `compare` puts it next to a real reference value (for example the share across all ads) */
export function Tile({ label, value, note, icon: Icon, compare }: { label: string; value: string; note?: string; icon?: LucideIcon; compare?: { text: string; ratio?: number; of?: number } }) {
  return (
    <div className="card rise p-4">
      <div className="flex items-start justify-between gap-2"><p className="text-[13px] text-soft">{label}</p>{Icon && <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-wash text-accent"><Icon size={15} aria-hidden /></span>}</div>
      <p className="num mt-1 text-2xl font-semibold tracking-tight">{value}</p>
      {note && <p className="mt-0.5 text-xs text-soft">{note}</p>}
      {compare && (
        <div className="mt-2.5 border-t border-line pt-2">
          {compare.ratio != null && <div className="mb-1 h-1.5 overflow-hidden rounded-full bg-hover" aria-hidden><div className="h-full rounded-full bg-s1" style={{ width: `${Math.min(100, Math.max(2, compare.ratio * 100))}%` }} /></div>}
          <p className="text-xs text-soft">{compare.text}</p>
        </div>
      )}
    </div>
  );
}

export function Empty({ title = "Nothing matches these filters", text = "Try a wider choice, or clear the filters above.", icon: Icon = SearchX }: { title?: string; text?: string; icon?: LucideIcon }) {
  return <div className="flex flex-col items-center gap-1 py-10 text-center"><span className="grid size-10 place-items-center rounded-full bg-hover text-soft"><Icon size={18} aria-hidden /></span><p className="mt-1 font-medium">{title}</p><p className="max-w-sm text-[13px] text-soft">{text}</p></div>;
}

/** a coloured round badge with the first letters of a name. No company logos are collected, so none are shown; this is a monogram, not a logo. */
export function Logo({ name, size = 36 }: { name: string; size?: number }) {
  const words = name.replace(/[^\p{L}\p{N} ]/gu, " ").split(/\s+/).filter(Boolean), letters = ((words[0]?.[0] ?? "?") + (words.length > 1 ? words[1][0] : "")).toUpperCase();
  let h = 0; for (const ch of name) h = (h * 31 + ch.codePointAt(0)!) >>> 0;
  const hue = h % 360;
  return <span aria-hidden title={`${name} (initials; logos are not collected)`} className="grid shrink-0 place-items-center rounded-xl font-semibold" style={{ width: size, height: size, fontSize: size * 0.38, background: `hsl(${hue} 55% 92%)`, color: `hsl(${hue} 60% 28%)`, border: `1px solid hsl(${hue} 40% 82%)` }}>{letters}</span>;
}

export const Skeleton = ({ className = "" }: { className?: string }) => <div className={`skeleton ${className}`} aria-hidden />;

export function ErrorState({ message, retry }: { message: string; retry?: () => unknown }) {
  return <div role="alert" className="card p-8 text-center"><span className="mx-auto grid size-10 place-items-center rounded-full bg-hover text-soft"><TriangleAlert size={18} aria-hidden /></span><p className="mt-2 font-medium">These numbers could not be loaded</p><p className="mt-1 text-soft">{message}</p>{retry && <button type="button" onClick={() => retry()} className="mt-3 rounded-lg border border-line px-3 py-1.5 hover:bg-hover">Try again</button>}</div>;
}

export function Warning({ children }: { children: ReactNode }) {
  return <p className="flex items-start gap-2 rounded-lg border px-3 py-2 text-[13px]" style={{ background: "var(--warn-bg)", borderColor: "var(--warn-line)", color: "var(--warn-ink)" }}><TriangleAlert size={15} className="mt-0.5 shrink-0" aria-hidden /><span>{children}</span></p>;
}

export function Notes({ items }: { items: string[] }) {
  return (
    <aside className="card mt-5 flex gap-2.5 p-4 text-[13px] text-soft" aria-label="How to read these numbers">
      <Info size={16} className="mt-0.5 shrink-0" aria-hidden /><ul className="space-y-1">{items.map((n) => <li key={n}>{n}</li>)}</ul>
    </aside>
  );
}

/** loading, failed and ready states of one request */
export function Load<T>({ q, children }: { q: { data?: T; error: ApiError | null; isPlaceholderData: boolean; refetch: () => unknown }; children: (d: T) => ReactNode }) {
  if (q.error && !q.isPlaceholderData && !q.data) return <ErrorState message={q.error.message} retry={q.refetch} />;
  if (!q.data)
    return (
      <div aria-busy="true" aria-label="Loading" role="status">
        <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">{[0, 1, 2, 3, 4, 5].map((i) => <div key={i} className="card p-4"><Skeleton className="h-3 w-20" /><Skeleton className="mt-3 h-7 w-24" /><Skeleton className="mt-3 h-3 w-28" /></div>)}</div>
        <div className="grid gap-5 md:grid-cols-2">{[0, 1, 2, 3].map((i) => <div key={i} className="card p-5"><Skeleton className="h-4 w-40" /><div className="mt-5 space-y-2.5">{[0, 1, 2, 3, 4, 5].map((k) => <Skeleton key={k} className="h-3.5" />)}</div></div>)}</div>
      </div>
    );
  return <div className={`transition-opacity ${q.isPlaceholderData ? "opacity-50" : ""}`} aria-busy={q.isPlaceholderData}>{children(q.data)}</div>;
}
