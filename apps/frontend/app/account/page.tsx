"use client";
import { useState } from "react";
import { Heading } from "@/components/shell";
import { btn, btn2, call, Card, download, Err, Field, Gate, input, useMe, useRefreshMe } from "@/lib/app";

function Body() {
  const me = useMe(), refresh = useRefreshMe(), [pw, setPw] = useState(""), [err, setErr] = useState<unknown>(), [confirm, setConfirm] = useState(false);
  return (
    <div className="grid max-w-3xl gap-5">
      <Card title="Your account"><dl className="grid grid-cols-[8rem_1fr] gap-y-1 text-[13px]"><dt className="text-soft">Email</dt><dd>{me.data?.email}</dd><dt className="text-soft">Role</dt><dd>{me.data?.role}</dd><dt className="text-soft">Email verified</dt><dd>{me.data?.email_verified ? "yes" : "no (not enforced)"}</dd></dl></Card>
      <Card title="Your data" note="Download everything stored about you, except the encrypted resume text, which only the resume page can open.">
        <button className={btn2} onClick={async () => download("my-careerpulse-data.json", JSON.stringify(await call("GET", "auth/export"), null, 2), "application/json")}>Download my data (JSON)</button>
      </Card>
      <Card title="Delete my account" note="Removes the account, every resume, saved job, rating, application and preference. This cannot be undone.">
        {!confirm ? <button className={btn2} onClick={() => setConfirm(true)}>Delete my account…</button> : (
          <form className="max-w-sm space-y-3" onSubmit={async (e) => { e.preventDefault(); setErr(undefined); try { await call("POST", "auth/delete-account", { password: pw }); await refresh(); window.location.href = "/"; } catch (x) { setErr(x); } }}>
            <Field label="Type your password to confirm"><input className={input} type="password" required value={pw} onChange={(e) => setPw(e.target.value)} /></Field><Err e={err} />
            <span className="flex gap-2"><button className={btn}>Delete everything</button><button type="button" className={btn2} onClick={() => setConfirm(false)}>Cancel</button></span>
          </form>)}
      </Card>
    </div>
  );
}
export default function Page() { return <><Heading title="Account" text="Your sign-in, your data and how to remove it." filters={false} /><Gate need="candidate"><Body /></Gate></>; }
