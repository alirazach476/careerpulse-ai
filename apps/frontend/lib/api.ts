"use client";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback } from "react";

export type Count = { name: string; ads: number };
export type Skill = { skill: string; ads: number; share: number };
export type PayGroup = { name: string; ads: number; employers: number; q1: number; median: number; q3: number; p10?: number | null; p90?: number | null };
export type Overview = {
  totals: { ads: number; confirmed_open: number; not_known_closed: number; closed: number; employers: number; countries: number; says_remote: number; says_hybrid: number; beginner: number; with_pay: number };
  fields: Count[]; levels: Count[]; countries: Count[]; employers: Count[]; skills: Skill[]; loaded_at: string | null; notes: string[];
};
export type Skills = { ads_read: number; ads_with_skills: number; skills: (Skill & { category: string; required_share: number | null })[]; by_field: { job_field: string; skill: string; share: number }[]; pairs: { skill_a: string; skill_b: string; together: number; lift: number | null }[]; notes: string[] };
export type Pay = { currency: string; currencies: Count[]; total: PayGroup | null; histogram: { low: number; high: number; ads: number }[]; by_field: PayGroup[]; by_level: PayGroup[]; by_country: PayGroup[]; groups_hidden: number; notes: string[] };
export type Locations = { countries: { name: string; ads: number; employers: number }[]; cities: { country: string; city: string; ads: number }[]; notes: string[] };
export type Trends = { months: { month: string; open: number; unknown: number; closed: number }[]; without_date: number; notes: string[] };
export type Employers = { total: number; page: number; page_size: number; items: { employer: string; ads: number; countries: number; main_field: string; main_country: string; with_pay: number }[] };
export type Dataset = { dataset: string; rows_total: number; ai_profiles: number; real_rows: number; real_ads_unique: number; real_ads_with_ai_text: number; loaded_at: string | null; rejected: number | null } & Record<"has_country" | "has_place" | "has_posted_date" | "has_employment_type" | "has_pay" | "has_link" | "text_from_ad", number | null>;
export type Finding = { id: string; question: string; answer: string; method: string; n: number; stats: Record<string, number>; chart: { kind: string; label: string; value: string; low?: string; high?: string; unit: string }; rows: Record<string, number | string>[]; limits: string[] };
export type Filters = { countries: Count[]; fields: Count[]; statuses: Record<string, string> };

export class ApiError extends Error {}

async function get<T>(path: string, params: Record<string, string | undefined>): Promise<T> {
  const q = new URLSearchParams(Object.entries(params).filter((e): e is [string, string] => !!e[1]));
  let r: Response;
  try { r = await fetch(`/api/v1/${path}?${q}`); } catch { throw new ApiError("The data service cannot be reached."); }
  if (!r.ok) {
    const detail = await r.json().then((x) => x.detail, () => null);
    throw new ApiError(typeof detail === "string" ? detail : `The data service did not answer (${r.status}). Check that the API is running.`);
  }
  return r.json();
}

/** previous numbers stay on screen while new ones load */
export function useApi<T>(path: string, params: Record<string, string | undefined> = {}) {
  return useQuery<T, ApiError>({ queryKey: [path, params], queryFn: () => get<T>(path, params), placeholderData: keepPreviousData });
}

/** filters live in the address bar, so a view can be bookmarked and survives moving between pages */
export function useFilters() {
  const router = useRouter(), path = usePathname(), sp = useSearchParams();
  const country = sp.get("country") ?? undefined, field = sp.get("field") ?? undefined, status = sp.get("status") ?? "current";
  const set = useCallback((change: Record<string, string | undefined>) => {
    const q = new URLSearchParams(sp);
    for (const [k, v] of Object.entries(change)) if (v) q.set(k, v); else q.delete(k);
    router.replace(`${path}${q.size ? `?${q}` : ""}`, { scroll: false });
  }, [router, path, sp]);
  return { country, field, status, set, params: { country, field, status }, query: sp.toString() };
}

export const full = (n: number) => Math.round(n).toLocaleString("en-US");
export const short = (n: number) => (Math.abs(n) >= 1e6 ? `${(n / 1e6).toFixed(n % 1e6 ? 1 : 0)}M` : Math.abs(n) >= 1e4 ? `${Math.round(n / 1e3)}K` : full(n));
export const pct = (x: number, d = 0) => `${(x * 100).toFixed(d)}%`;
export const month = (iso: string) => new Date(iso + (iso.length === 10 ? "T00:00:00" : "")).toLocaleDateString("en-GB", { month: "short", year: "numeric" });

export type Flows = { field_to_level: { source: string; target: string; ads: number }[]; level_to_mode: { source: string; target: string; ads: number }[]; notes: string[] };
