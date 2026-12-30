"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { btn, call, Card, Err, Field, input, useRefreshMe } from "@/lib/app";

export default function Page() {
  const [token, setToken] = useState(""), [msg, setMsg] = useState(""), [err, setErr] = useState<unknown>(), refresh = useRefreshMe();
  useEffect(() => { setToken(new URLSearchParams(window.location.search).get("token") ?? ""); }, []);
  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <Card title="Confirm your email" note="Paste the code from the email, or open the link in it.">
        <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); setErr(undefined); try { await call("POST", "auth/verify-email", { token }); setMsg("Your email is confirmed."); refresh(); } catch (x) { setErr(x); } }}>
          <Field label="One-time code"><input className={input} required value={token} onChange={(e) => setToken(e.target.value)} /></Field>
          <Err e={err} /><button className={`${btn} w-full`}>Confirm</button>
        </form>
        {msg && <p role="status" className="mt-3 text-[13px]">{msg} <Link href="/login" className="underline">Sign in</Link></p>}
      </Card>
    </div>
  );
}
