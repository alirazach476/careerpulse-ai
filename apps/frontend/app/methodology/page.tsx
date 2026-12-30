"use client";
import { Heading } from "@/components/shell";
import { Card, Json, useGet } from "@/lib/app";

export default function Page() {
  const q = useGet<Record<string, unknown>>("methodology");
  return (
    <>
      <Heading title="Methodology" text="How the data is collected and how well each part works, measured on held-out data. These numbers are read from evaluation reports, not typed in." filters={false} />
      {q.isLoading ? <div className="h-40 animate-pulse card" /> : !q.data ? <p role="alert">{q.error?.message}</p> :
        <div className="space-y-4">{Object.entries(q.data).map(([k, v]) => <Card key={k} title={k.replace(/_/g, " ")}><Json v={v} /></Card>)}</div>}
    </>
  );
}
