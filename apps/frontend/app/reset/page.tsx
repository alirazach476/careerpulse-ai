"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { btn, call, Card, Err, Field, input } from "@/lib/app";

export default function Page() {
  const [email, setEmail] = useState(""), [token, setToken] = useState(""), [pw, setPw] = useState(""), [err, setErr] = useState<unknown>(), [msg, setMsg] = useState(""), [dev, setDev] = useState("");
  useEffect(() => { const t = new URLSearchParams(window.location.search).get("token"); if (t) setToken(t); }, []);
  return (
    <div className="mx-auto max-w-md space-y-5 px-4 py-12">
      <Card title="Reset your password" note="If the site has email set up, the link or code arrives by email. In development without email, the code is shown on this page instead.">
        <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); setErr(undefined); try { const r = await call<{ message: string; dev_token?: string }>("POST", "auth/password-reset/request", { email }); setMsg(r.message); if (r.dev_token) { setDev(r.dev_token); setToken(r.dev_token); } } catch (x) { setErr(x); } }}>
          <Field label="Email"><input className={input} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field><button className={btn}>Create a reset token</button>
        </form>
        {msg && <p role="status" className="mt-3 text-[13px] text-soft">{msg}{dev && " The token is filled in below."}</p>}
      </Card>
      <Card title="Choose a new password">
        <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); setErr(undefined); try { await call("POST", "auth/password-reset/confirm", { token, new_password: pw }); setMsg("Password changed. Every session was signed out."); } catch (x) { setErr(x); } }}>
          <Field label="One-time token"><input className={input} required value={token} onChange={(e) => setToken(e.target.value)} /></Field>
          <Field label="New password"><input className={input} type="password" autoComplete="new-password" required minLength={10} value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
          <Err e={err} /><button className={btn}>Change password</button>
        </form>
        <p className="mt-3 text-[13px]"><Link href="/login" className="underline">Back to sign in</Link></p>
      </Card>
    </div>
  );
}
