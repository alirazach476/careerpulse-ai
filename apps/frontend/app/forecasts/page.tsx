"use client";
import { Heading } from "@/components/shell";
import { Notes, Warning } from "@/components/ui";
import { Card, useGet } from "@/lib/app";

type F = { available: boolean; forecasts: unknown[]; reasons: string[]; detail?: string; bayesian_check?: { publishable: boolean; mase_vs_naive_ratio: number; interval_80_coverage: number; naive_interval_80_coverage: number; reasons: string[] } | null };
type M = { models: { name: string; available: boolean; reasons?: string[] }[] };

export default function Page() {
  const f = useGet<F>("forecasts/skills"), m = useGet<M>("models");
  return (
    <>
      <Heading title="Forecasts" text="Future skill and occupation demand." filters={false} />
      <Warning>No forecast is shown. The history is too short, and its volume follows how much we collected, not the market.</Warning>
      <div className="mt-5 grid max-w-3xl gap-5">
        <Card title="Why not" note="Checks run on the monthly counts we hold (data sufficiency)">
          {f.isLoading ? <p className="text-soft">Loading…</p> : <ul className="list-disc space-y-1 pl-5 text-[13px]">{(f.data?.reasons ?? []).map((r) => <li key={r}>{r}</li>)}</ul>}
        </Card>
        {f.data?.bayesian_check && (
          <Card title="A Bayesian model was tried too" note="Same past months, same one-month-ahead test, measured not assumed">
            <ul className="list-disc space-y-1 pl-5 text-[13px]">
              <li>Its error is {f.data.bayesian_check.mase_vs_naive_ratio} times the naive guess (above 1 means worse), so it is not shown either.</li>
              <li>Its 80% range holds {Math.round(f.data.bayesian_check.interval_80_coverage * 100)}% of real values; the naive guess&apos;s range holds {Math.round(f.data.bayesian_check.naive_interval_80_coverage * 100)}%. A more honest range, not a better forecast.</li>
            </ul>
          </Card>
        )}
        <Card title="Model status"><ul className="space-y-1 text-[13px]">{(m.data?.models ?? []).filter((x) => x.name.includes("forecast")).map((x) => <li key={x.name}>{x.name}: {x.available ? "available" : "not available (refused by its own checks)"}</li>)}</ul></Card>
      </div>
      <Notes items={["Showing a curve anyway would look informative and would not be true. A forecast appears here only when it beats a naive guess on past data and the history is long enough (24 months with enough ads).", "Historical monthly counts are on the Overview page, with the same caution about collection changes."]} />
    </>
  );
}
