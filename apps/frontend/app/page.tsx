"use client";
import { ArrowRight, Bot, Compass, FileText, Lock, Search, ShieldCheck, Sparkles, Target } from "lucide-react";
import Link from "next/link";
import { Tile } from "@/components/ui";
import { full, type Overview, useApi } from "@/lib/api";
import { btn, useGet } from "@/lib/app";

type Method = { sources: { registered: number; by_permission_status: Record<string, number>; rule: string }; salary_model: { mae_usd: number; r2: number } | null; no_language_model: string; privacy: string[]; coverage: string };

const FAQ = [
  ["Where do the jobs come from?", "From sources we are allowed to collect from: official APIs, open data and company career pages that permit it. Sources without permission are marked and not collected. LinkedIn, Indeed and Glassdoor are not scraped."],
  ["Are the numbers the whole job market?", "No. They describe the advertisements we hold. A place with no ads here may simply be a place our sources do not cover."],
  ["Does it use a language model?", "No. Answers come from database queries and quoted passages, so nothing is invented. Interview preparation and written career plans are therefore not offered."],
  ["What happens to my resume?", "It is stored encrypted for your account only, never added to a search index, and deleted when you delete it, when the retention period ends, or with the account."],
  ["Is a compatibility score the chance of getting hired?", "No. It measures how well your listed skills and text fit an ad. Education is not scored because ads carry no reliable education requirement."],
  ["Why is there no forecast?", "The history we hold is too short, and its volume follows how much we collected. A forecast is shown only when it beats a naive guess."],
];

export default function Page() {
  const ov = useApi<Overview>("analytics/overview", { status: "current" }), m = useGet<Method>("methodology");
  const t = ov.data?.totals, card = "card p-5";
  return (
    <>
      <section className="bg-[var(--side)] text-[var(--side-on)]"><div className="mx-auto max-w-[1180px] px-4 py-16 sm:px-6 sm:py-20">
        <p className="text-sm text-[var(--side-ink)]">Job market intelligence from real advertisements</p>
        <h1 className="mt-2 max-w-3xl text-3xl font-semibold tracking-tight sm:text-4xl">See what employers ask for, then check how your own profile fits.</h1>
        <p className="mt-4 max-w-2xl text-[var(--side-ink)]">CareerPulse AI turns collected job ads into counts of skills, pay and places, finds open jobs that match your resume, and shows every source and every limit next to the numbers.</p>
        <p className="mt-7 flex flex-wrap gap-3"><Link href="/overview" className={btn}>Open the dashboard <ArrowRight size={15} aria-hidden /></Link><Link href="/copilot" className="inline-flex h-9 items-center px-2 text-[13px] text-[var(--side-ink)] underline">Try the Career Copilot</Link></p>
      </div></section>
      <div className="mx-auto max-w-[1180px] space-y-14 px-4 py-12 sm:px-6">
        <section aria-labelledby="live"><h2 id="live" className="text-lg font-semibold">The market today, from our data</h2><p className="mt-1 text-[13px] text-soft">Read live from the warehouse, not typed in.</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-busy={!t}>
            {t ? <><Tile label="Ads not known to be closed" value={full(t.ads)} note={`${full(t.confirmed_open)} confirmed open`} /><Tile label="Employers" value={full(t.employers)} /><Tile label="Countries" value={String(t.countries)} /><Tile label="Ads that state pay" value={full(t.with_pay)} note="advertised pay only" /></> : [0, 1, 2, 3].map((i) => <div key={i} className="h-24 animate-pulse card" />)}
          </div>
          {ov.error && <p className="mt-3 text-[13px] text-soft">The live numbers could not be loaded. Start the API to see them.</p>}
        </section>
        <section aria-labelledby="cap"><h2 id="cap" className="text-lg font-semibold">What you can do</h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[[Search, "Explore jobs", "Search ads by keyword or meaning, filter by place, level, work mode and pay stated in the ad, and open the original posting.", "/jobs"],
              [Sparkles, "Skills and pay", "Which skills ads name most, what advertised pay looks like, and where ads are, with counts and coverage on every chart.", "/skills"],
              [FileText, "Resume check", "Upload a resume, correct what was read from it, and see keyword coverage for a job. It is not an ATS score.", "/resume"],
              [Target, "Matching", "Jobs ranked by how your skills and text fit, with matched and missing skills and a plain explanation for each.", "/recommendations"],
              [Bot, "Career Copilot", "Ask questions. It runs approved database tools, shows the steps and quotes its sources, and says so when it does not know.", "/copilot"],
              [Compass, "Career roadmaps", "For every job field and common role: the skills ads ask for, from foundation to specialist, counted from real ads.", "/roadmaps"],
              [ShieldCheck, "Transparent methods", "Every model has a card with its measured error and its limits. Nothing is shown as real that is not.", "/methodology"]].map(([Icon, t, d, h]) => {
              const I = Icon as typeof Search; return <Link key={h as string} href={h as string} className={`${card} block hover:bg-hover`}><I size={20} className="text-s1" aria-hidden /><h3 className="mt-3 font-semibold">{t as string}</h3><p className="mt-1 text-[13px] text-soft">{d as string}</p></Link>;
            })}
          </div>
        </section>
        <section aria-labelledby="src" className="grid gap-6 md:grid-cols-2">
          <div><h2 id="src" className="text-lg font-semibold">Where the data comes from</h2><p className="mt-2 text-[13px] text-soft">{m.data?.sources.rule ?? "Only sources marked approved are collected."}</p>
            {m.data && <p className="mt-3 text-[13px]">{m.data.sources.registered} sources are registered: {Object.entries(m.data.sources.by_permission_status).map(([k, v]) => `${v} ${k}`).join(", ")}. {m.data.coverage}</p>}
            <p className="mt-3 text-[13px] text-soft">Pay is shown only when an ad states it. Estimates from a model are labelled and kept apart from stated pay.</p></div>
          <div><h2 className="text-lg font-semibold">Privacy</h2><ul className="mt-2 space-y-1.5 text-[13px] text-soft">{(m.data?.privacy ?? []).map((p) => <li key={p} className="flex gap-2"><Lock size={14} className="mt-0.5 shrink-0" aria-hidden />{p}</li>)}</ul></div>
        </section>
        <section aria-labelledby="tech"><h2 id="tech" className="text-lg font-semibold">How it is built</h2>
          <p className="mt-2 max-w-3xl text-[13px] text-soft">Collection with permission checks, a PostgreSQL warehouse with tested transformations (dbt), rule-based and statistical text reading, models with measured error (gradient boosting for pay, linear models for job field), a search index with vectors, and an agent graph that plans, calls typed tools and validates every claim. {m.data?.no_language_model}</p>
          <p className="mt-3"><Link href="/methodology" className="text-[13px] underline">Read the methodology and measured results</Link></p></section>
        <section aria-labelledby="faq"><h2 id="faq" className="text-lg font-semibold">Questions</h2>
          <div className="mt-3 divide-y divide-line card">{FAQ.map(([q, a]) => <details key={q} className="group p-4"><summary className="cursor-pointer font-medium">{q}</summary><p className="mt-2 text-[13px] text-soft">{a}</p></details>)}</div></section>
        <section className="rounded-xl bg-[var(--side)] p-8 text-center text-[var(--side-on)]"><h2 className="text-lg font-semibold">Start with the data, or with your resume</h2><p className="mt-4 flex flex-wrap justify-center gap-3"><Link href="/overview" className={btn}>Open the dashboard</Link></p></section>
      </div>
      <footer className="border-t border-line py-6 text-center text-xs text-soft">CareerPulse AI. Counts describe the advertisements we collected, not the whole job market.</footer>
    </>
  );
}
