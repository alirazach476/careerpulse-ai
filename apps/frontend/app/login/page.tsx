"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { btn, call, Card, Err, Field, input, useRefreshMe } from "@/lib/app";

export default function Page() {
  const [email, setEmail] = useState(""), [pw, setPw] = useState(""), [err, setErr] = useState<unknown>(), [busy, setBusy] = useState(false);
  const router = useRouter(), refresh = useRefreshMe();
  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <Card title="Sign in" note="Your resume, saved jobs and applications are tied to your account.">
        <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); setBusy(true); setErr(undefined); try { await call("POST", "auth/login", { email, password: pw }); await refresh(); router.push("/overview"); } catch (x) { setErr(x); } finally { setBusy(false); } }}>
          <Field label="Email"><input className={input} type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Field label="Password"><input className={input} type="password" autoComplete="current-password" required value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
          <Err e={err} />
          <button className={`${btn} w-full`} disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        </form>
        <p className="mt-4 flex justify-between text-[13px] text-soft"><Link href="/register" className="underline">Create an account</Link><Link href="/reset" className="underline">Forgot the password?</Link></p>
      </Card>
    </div>
  );
}
