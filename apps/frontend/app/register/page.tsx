"use client";
import Link from "next/link";
import { useState } from "react";
import { btn, btn2, call, Card, Err, Field, input } from "@/lib/app";

type Out = { message: string; dev_token?: string; dev_note?: string };

export default function Page() {
  const [email, setEmail] = useState(""), [pw, setPw] = useState(""), [err, setErr] = useState<unknown>(), [out, setOut] = useState<Out>(), [done, setDone] = useState("");
  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <Card title="Create an account" note="Free. Candidates can store resumes and applications; you can delete everything at any time.">
        {!out ? (
          <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); setErr(undefined); try { setOut(await call<Out>("POST", "auth/register", { email, password: pw })); } catch (x) { setErr(x); } }}>
            <Field label="Email"><input className={input} type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
            <Field label="Password" hint="At least 10 characters, not an easy-to-guess one."><input className={input} type="password" autoComplete="new-password" required minLength={10} value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
            <Err e={err} /><button className={`${btn} w-full`}>Create account</button>
            <p className="text-xs text-soft">Your password is stored as a salted hash. If the server has email set up, the confirmation code arrives by email.</p>
          </form>
        ) : (
          <div className="space-y-3 text-[13px]">
            <p>{out.message}</p>
            {out.dev_token && <><p className="rounded-lg border border-line bg-hover p-3 text-soft">{out.dev_note}</p>
              {done ? <p role="status" className="font-medium">{done} <Link href="/login" className="underline">Sign in</Link></p> : <button className={btn2} onClick={async () => { try { await call("POST", "auth/verify-email", { token: out.dev_token }); setDone("Email verified."); } catch (x) { setErr(x); } }}>Verify my email now</button>}</>}
            <Err e={err} />
            {!out.dev_token && <Link href="/login" className="underline">Go to sign in</Link>}
          </div>
        )}
      </Card>
    </div>
  );
}
