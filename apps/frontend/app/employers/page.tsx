"use client";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Heading } from "@/components/shell";
import { DataTable, Empty, Load, Notes } from "@/components/ui";
import { type Employers, full, useApi, useFilters } from "@/lib/api";

export default function Page() {
  const f = useFilters(), [text, setText] = useState(""), [search, setSearch] = useState(""), [page, setPage] = useState(1);
  useEffect(() => { const t = setTimeout(() => setSearch(text.trim().length > 1 ? text.trim() : ""), 300); return () => clearTimeout(t); }, [text]);
  useEffect(() => setPage(1), [search, f.country, f.field, f.status]);
  const q = useApi<Employers>("analytics/employers", { ...f.params, search, page: String(page) });
  const btn = "grid size-9 place-items-center rounded-lg border border-line bg-card disabled:opacity-40";
  return (
    <>
      <Heading title="Employers" text="Every employer with real ads, sorted by number of ads." />
      <label className="mb-4 flex h-10 max-w-sm items-center gap-2 rounded-lg border border-line bg-card px-3"><Search size={16} className="text-soft" aria-hidden /><input type="search" value={text} maxLength={80} onChange={(e) => setText(e.target.value)} placeholder="Find an employer" aria-label="Find an employer" className="w-full bg-transparent outline-none" /></label>
      <Load q={q}>{(d) => {
        const pages = Math.max(1, Math.ceil(d.total / d.page_size));
        return (
          <>
            <section className="card p-5">
              {d.items.length === 0 ? <Empty /> : <DataTable rows={d.items} columns={[{ key: "employer", label: "Employer" }, { key: "ads", label: "Ads", right: true, format: full }, { key: "main_field", label: "Main field" }, { key: "main_country", label: "Main country" }, { key: "countries", label: "Countries", right: true, format: full }, { key: "with_pay", label: "Ads with pay", right: true, format: full }]} />}
            </section>
            <div className="mt-3 flex items-center justify-between text-[13px] text-soft">
              <span aria-live="polite">{full(d.total)} employers, page {full(d.page)} of {full(pages)}</span>
              <span className="flex gap-2"><button type="button" className={btn} aria-label="Previous page" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft size={16} /></button><button type="button" className={btn} aria-label="Next page" disabled={page >= pages} onClick={() => setPage(page + 1)}><ChevronRight size={16} /></button></span>
            </div>
            <Notes items={["Names are matched after removing punctuation and capital letters. Branches written differently count as separate employers.", "An employer with many ads may only publish more openly than others."]} />
          </>
        );
      }}</Load>
    </>
  );
}
