"use client";
import { GitCompare, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Heading } from "@/components/shell";
import { Empty, Load, Logo, Notes } from "@/components/ui";
import { full } from "@/lib/api";
import { btn2, Field, input, useGet } from "@/lib/app";

type L = { has_more: boolean; items: { employer_key: number; employer: string; ads: number; countries: number }[]; note: string };
export default function Page() {
  const [s, setS] = useState(""), [page, setPage] = useState(1), q = useGet<L>(`companies?page=${page}&page_size=24${s.length > 1 ? `&search=${encodeURIComponent(s)}` : ""}`);
  return (
    <>
      <Heading title="Companies" text="Employers with ads in our data. Open one to see its hiring, skills and pay, or compare up to four side by side." filters={false} />
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div className="w-full max-w-sm"><Field label="Search by name"><span className="relative block"><Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-soft" aria-hidden /><input className={`${input} pl-8`} value={s} maxLength={80} onChange={(e) => { setS(e.target.value); setPage(1); }} /></span></Field></div>
        <Link href="/companies/compare" className={btn2}><GitCompare size={14} aria-hidden />Compare companies</Link>
      </div>
      <Load q={q}>{(d) => d.items.length === 0 ? <div className="card"><Empty title="No employer found" text="Check the spelling, or try a shorter name." /></div> : (
        <>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{d.items.map((c) => (
            <li key={c.employer_key}><Link href={`/companies/${c.employer_key}`} className="card rise flex items-center gap-3 p-3.5 hover:border-[var(--s1)]"><Logo name={c.employer} size={42} />
              <span className="min-w-0"><span className="block truncate font-medium">{c.employer}</span><span className="num block text-xs text-soft">{full(c.ads)} ads · {c.countries} {c.countries === 1 ? "country" : "countries"}</span></span></Link></li>))}</ul>
          <div className="mt-4 flex items-center justify-between text-[13px] text-soft"><span>Page {page}</span><span className="flex gap-2"><button className={btn2} disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button><button className={btn2} disabled={!d.has_more} onClick={() => setPage(page + 1)}>Next</button></span></div>
          <Notes items={[d.note, "Company logos are not collected (no source gives them with a licence), so each employer shows its initials."]} />
        </>)}</Load>
    </>
  );
}
