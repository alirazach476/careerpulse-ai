"use client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BookOpen, Compass, Network, GitCompare, PanelLeftClose, PanelLeftOpen, Search as SearchIcon, Briefcase, Building2, ClipboardList, Database, FileBarChart, FileText, FlaskConical, Gauge, LayoutDashboard, LineChart, Map as MapIcon, Menu, MessageSquare, Moon, Route, Settings, Sparkles, Sun, Target, Wallet, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, type ReactNode, Suspense, useContext, useEffect, useState } from "react";
import { full, type Filters, useApi, useFilters } from "@/lib/api";
import { ROLES, useMe } from "@/lib/app";

const ThemeContext = createContext<{ theme: string; flip: () => void }>({ theme: "light", flip: () => {} });
export const useTheme = () => useContext(ThemeContext);

type Page = { href: string; label: string; icon: typeof Gauge; need?: string };
const GROUPS: { title: string; pages: Page[] }[] = [
  { title: "Market", pages: [
    { href: "/overview", label: "Overview", icon: LayoutDashboard }, { href: "/skills", label: "Skills", icon: Sparkles }, { href: "/pay", label: "Pay", icon: Wallet },
    { href: "/places", label: "Places", icon: MapIcon }, { href: "/employers", label: "Employers", icon: Building2 }, { href: "/forecasts", label: "Forecasts", icon: LineChart } ] },
  { title: "Jobs", pages: [{ href: "/jobs", label: "Job explorer", icon: Briefcase }, { href: "/companies", label: "Companies", icon: Building2 }, { href: "/companies/compare", label: "Compare companies", icon: GitCompare }, { href: "/tracker", label: "Applications", icon: ClipboardList, need: "candidate" }] },
  { title: "Career", pages: [
    { href: "/resume", label: "Resume", icon: FileText, need: "candidate" }, { href: "/recommendations", label: "Recommendations", icon: Target, need: "candidate" },
    { href: "/roadmaps", label: "Career roadmaps", icon: Compass }, { href: "/career-graph", label: "Career graph", icon: Network }, { href: "/roadmap", label: "My skill gap", icon: Route, need: "candidate" }, { href: "/copilot", label: "Career Copilot", icon: MessageSquare }, { href: "/interviews", label: "Interview prep", icon: BookOpen } ] },
  { title: "Insight", pages: [{ href: "/research", label: "Research", icon: FlaskConical }, { href: "/reports", label: "Reports", icon: FileBarChart, need: "researcher" }, { href: "/data", label: "Data quality", icon: Database }, { href: "/methodology", label: "Methodology", icon: BookOpen }] },
  { title: "Administration", pages: [{ href: "/admin", label: "Monitoring and admin", icon: Settings, need: "researcher" }] },
];
const BARE = ["/", "/login", "/register", "/reset", "/verify"];

function Nav({ onGo, slim = false }: { onGo?: () => void; slim?: boolean }) {
  const path = usePathname(), { query } = useFilters(), me = useMe(), role = me.data?.role ?? "guest";
  const best = GROUPS.flatMap((g) => g.pages).map((p) => p.href).filter((h) => path === h || (h !== "/" && path.startsWith(h + "/"))).sort((a, b) => b.length - a.length)[0];
  return (
    <nav aria-label="Pages" className="space-y-3">
      {GROUPS.map((g) => {
        const pages = g.pages.filter((p) => !p.need || ROLES[role] >= ROLES[p.need]);
        return pages.length === 0 ? null : (
          <div key={g.title}>
            {slim ? <hr className="mx-3 mb-2 border-white/10" /> : <p className="mb-1 px-3 text-[11px] font-medium uppercase tracking-wide text-[var(--side-ink)]/70">{g.title}</p>}
            <div className="space-y-0.5">{pages.map(({ href, label, icon: Icon }) => {
              const on = href === best;
              return (
                <Link key={href} href={`${href}${query && ["/overview", "/skills", "/pay", "/places", "/employers", "/data"].includes(href) ? `?${query}` : ""}`} onClick={onGo} aria-current={on ? "page" : undefined}
                  title={slim ? label : undefined} aria-label={slim ? label : undefined} className={`relative flex items-center gap-3 rounded-lg px-3 py-1.5 ${slim ? "justify-center" : ""} ${on ? "bg-white/12 font-medium text-[var(--side-on)] before:absolute before:inset-y-1.5 before:left-0 before:w-0.5 before:rounded before:bg-[var(--s1)]" : "text-[var(--side-ink)] hover:bg-white/6 hover:text-[var(--side-on)]"}`}>
                  <Icon size={16} aria-hidden />{!slim && label}
                </Link>
              );
            })}</div>
          </div>
        );
      })}
    </nav>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { staleTime: 5 * 60_000, retry: 1, refetchOnWindowFocus: false } } }));
  const [theme, setTheme] = useState("light"), [open, setOpen] = useState(false), [slim, setSlim] = useState(false), path = usePathname(), router = useRouter();
  useEffect(() => { try { setSlim(localStorage.getItem("side") === "slim"); } catch { /* none */ } }, []);
  const toggle = () => { const n = !slim; setSlim(n); try { localStorage.setItem("side", n ? "slim" : "wide"); } catch { /* this visit only */ } };
  useEffect(() => setTheme(document.documentElement.dataset.theme ?? "light"), []);
  const flip = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("theme", next); } catch { /* private window: the choice lasts for this visit */ }
    setTheme(next);
  };
  const brand = <Link href="/" className="text-[15px] font-semibold text-[var(--side-on)]">CareerPulse<span className="ml-1 font-normal text-[var(--side-ink)]">AI</span></Link>;
  const button = <button type="button" onClick={flip} aria-label={theme === "dark" ? "Use light colours" : "Use dark colours"} className="rounded-md p-2 text-[var(--side-ink)] hover:bg-white/10 hover:text-[var(--side-on)]">{theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}</button>;
  if (BARE.includes(path))
    return <QueryClientProvider client={client}><ThemeContext value={{ theme, flip }}><Suspense>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-3">Skip to content</a>
      <header className="bg-[var(--side)]"><div className="mx-auto flex max-w-[1180px] items-center justify-between px-4 py-3 sm:px-6">{brand}<span className="flex items-center gap-1">
        <Link href="/overview" className="hidden rounded-md px-3 py-1.5 text-[13px] text-[var(--side-ink)] hover:text-[var(--side-on)] sm:block">Dashboard</Link><Link href="/methodology" className="hidden rounded-md px-3 py-1.5 text-[13px] text-[var(--side-ink)] hover:text-[var(--side-on)] sm:block">Methodology</Link>
        {button}</span></div></header>
      <main id="main">{children}</main>
    </Suspense></ThemeContext></QueryClientProvider>;
  return (
    <QueryClientProvider client={client}><ThemeContext value={{ theme, flip }}><Suspense>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-3">Skip to content</a>
      <div className="min-h-screen lg:flex">
        <aside className={`side hidden shrink-0 bg-[var(--side)] lg:block ${slim ? "w-[72px]" : "w-[248px]"}`} aria-label="Sidebar">
          <div className="sticky top-0 flex h-screen flex-col overflow-y-auto p-3">
            <div className={`mb-5 flex items-center ${slim ? "justify-center" : "justify-between pl-2"}`}>{slim ? <Link href="/" aria-label="CareerPulse AI home" className="grid size-9 place-items-center rounded-lg bg-[var(--s1)] text-sm font-bold text-white dark:text-slate-950">CP</Link> : brand}
              {!slim && <button type="button" onClick={toggle} aria-label="Collapse the sidebar" title="Collapse" className="rounded-md p-2 text-[var(--side-ink)] hover:bg-white/10 hover:text-[var(--side-on)]"><PanelLeftClose size={17} /></button>}</div>
            {slim && <button type="button" onClick={toggle} aria-label="Expand the sidebar" title="Expand" className="mb-3 grid place-items-center rounded-md p-2 text-[var(--side-ink)] hover:bg-white/10 hover:text-[var(--side-on)]"><PanelLeftOpen size={17} /></button>}
            <div className="flex-1"><Nav slim={slim} /></div>
          </div>
        </aside>
        <div className="min-w-0 flex-1">
          <header className="sticky top-0 z-30 flex items-center gap-2 border-b border-line bg-[color-mix(in_srgb,var(--page)_88%,transparent)] px-4 py-2 backdrop-blur sm:px-6 lg:px-8">
            <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} aria-controls="drawer" aria-label="Menu" className="rounded-md p-2 hover:bg-hover lg:hidden">{open ? <X size={18} /> : <Menu size={18} />}</button>
            <Link href="/" className="font-semibold lg:hidden">CareerPulse<span className="ml-1 font-normal text-soft">AI</span></Link>
            <form role="search" onSubmit={(e) => { e.preventDefault(); const q = new FormData(e.currentTarget).get("q"); if (q) router.push(`/jobs?q=${encodeURIComponent(String(q))}`); }} className="relative ml-auto max-w-sm flex-1 lg:ml-0">
              <SearchIcon size={15} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-soft" aria-hidden />
              <input name="q" type="search" aria-label="Search jobs by title" placeholder="Search jobs by title" maxLength={100} className="h-9 w-full rounded-lg border border-line bg-card pl-8 pr-2.5 text-[13px] placeholder:text-soft" />
            </form>
            <span className="ml-auto hidden lg:block" />
            <button type="button" onClick={flip} aria-label={theme === "dark" ? "Use light colours" : "Use dark colours"} className="rounded-md p-2 text-soft hover:bg-hover hover:text-ink">{theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}</button>
          </header>
          {open && <div id="drawer" className="max-h-[78vh] overflow-y-auto bg-[var(--side)] p-3 lg:hidden"><Nav onGo={() => setOpen(false)} /></div>}
          <main id="main" className="mx-auto w-full max-w-[1320px] min-w-0 px-4 py-6 sm:px-6 lg:px-8">{children}</main>
        </div>
      </div>
    </Suspense></ThemeContext></QueryClientProvider>
  );
}

export function Heading({ title, text, filters = true, status = true }: { title: string; text: string; filters?: boolean; status?: boolean }) {
  return <div className="mb-5"><h1 className="text-xl font-semibold tracking-tight">{title}</h1><p className="mt-1 max-w-3xl text-soft">{text}</p>{filters && <FilterRow status={status} />}</div>;
}

function FilterRow({ status: withStatus }: { status: boolean }) {
  const f = useFilters(), { data } = useApi<Filters>("filters", { status: f.status });
  const box = "h-9 min-w-0 rounded-lg border border-line bg-card px-2.5 text-[13px] text-ink";
  return (
    <form className="mt-4 flex flex-wrap items-center gap-2" aria-label="Filters" onSubmit={(e) => e.preventDefault()}>
      {withStatus && <select aria-label="Ad status" className={box} value={f.status} onChange={(e) => f.set({ status: e.target.value === "current" ? undefined : e.target.value })}>
        {Object.entries(data?.statuses ?? { [f.status]: "Not known to be closed" }).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select>}
      <select aria-label="Country" className={`${box} max-w-56`} value={f.country ?? ""} onChange={(e) => f.set({ country: e.target.value })}>
        <option value="">All countries</option>{f.country && !data && <option>{f.country}</option>}
        {data?.countries.map((c) => <option key={c.name} value={c.name}>{c.name} ({full(c.ads)})</option>)}
      </select>
      <select aria-label="Job field" className={`${box} max-w-64`} value={f.field ?? ""} onChange={(e) => f.set({ field: e.target.value })}>
        <option value="">All job fields</option>{f.field && !data && <option>{f.field}</option>}
        {data?.fields.map((c) => <option key={c.name} value={c.name}>{c.name} ({full(c.ads)})</option>)}
      </select>
      {(f.country || f.field || f.status !== "current") && <button type="button" onClick={() => f.set({ country: undefined, field: undefined, status: undefined })} className="h-9 rounded-lg px-2.5 text-[13px] text-accent hover:bg-hover">Clear filters</button>}
    </form>
  );
}
