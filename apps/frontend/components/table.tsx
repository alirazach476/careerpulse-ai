"use client";
import { flexRender, getCoreRowModel, getSortedRowModel, type SortingState, useReactTable, type ColumnDef } from "@tanstack/react-table";
import { ArrowDown, ArrowUp } from "lucide-react";
import { type ReactNode, useMemo, useState } from "react";

/** sortable table (TanStack Table): click a heading to sort, click again to reverse */
export function DataTable({ rows, cols, render, max = 200 }: { rows: Record<string, unknown>[]; cols: string[]; render: (v: unknown) => ReactNode; max?: number }) {
  const [sorting, setSorting] = useState<SortingState>([]);
  const columns = useMemo<ColumnDef<Record<string, unknown>>[]>(() => cols.map((c) => ({
    id: c, header: c, accessorFn: (r) => r[c],
    cell: (i) => render(i.getValue()),
    sortingFn: (a, b, id) => { const x = a.getValue(id), y = b.getValue(id); return typeof x === "number" && typeof y === "number" ? x - y : String(x ?? "").localeCompare(String(y ?? ""), undefined, { numeric: true }); },
  })), [cols, render]);
  const t = useReactTable({ data: rows.slice(0, max), columns, state: { sorting }, onSortingChange: setSorting, getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel() });
  return (
    <div className="max-h-96 overflow-auto" tabIndex={0} role="region" aria-label="Table, scrollable"><table className="w-full text-[12px]">
      <thead>{t.getHeaderGroups().map((g) => <tr key={g.id} className="text-left text-soft">{g.headers.map((h) => {
        const dir = h.column.getIsSorted();
        return <th key={h.id} className="sticky top-0 bg-card pr-3 pb-1 font-medium" aria-sort={dir === "asc" ? "ascending" : dir === "desc" ? "descending" : "none"}>
          <button type="button" className="inline-flex items-center gap-1" onClick={h.column.getToggleSortingHandler()}>{flexRender(h.column.columnDef.header, h.getContext())}{dir === "asc" ? <ArrowUp size={11} aria-hidden /> : dir === "desc" ? <ArrowDown size={11} aria-hidden /> : null}</button></th>; })}</tr>)}</thead>
      <tbody>{t.getRowModel().rows.map((r) => <tr key={r.id} className="border-t border-line/60 align-top">{r.getVisibleCells().map((c) => <td key={c.id} className="py-1 pr-3">{flexRender(c.column.columnDef.cell, c.getContext())}</td>)}</tr>)}</tbody>
    </table>{rows.length > max && <p className="mt-1 text-[11px] text-soft">First {max} of {rows.length} rows.</p>}</div>
  );
}
