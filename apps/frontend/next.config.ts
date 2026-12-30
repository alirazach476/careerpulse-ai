import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone", // a small self-contained server for the container image
  // the browser only talks to this site; requests under /api go on to the Python API
  rewrites: async () => [{ source: "/api/:path*", destination: `${process.env.API_URL ?? "http://127.0.0.1:8000"}/api/:path*` }],
  headers: async () => [{ source: "/:path*", headers: [
    { key: "Content-Security-Policy", value: "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'" },
    { key: "X-Content-Type-Options", value: "nosniff" }, { key: "Referrer-Policy", value: "same-origin" }, { key: "X-Frame-Options", value: "DENY" } ] }],
  experimental: { proxyTimeout: 180000 }, // the first matching run per country loads a model and takes about a minute
  turbopack: { root: import.meta.dirname },
};
export default config;
