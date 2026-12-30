import { GeistSans } from "geist/font/sans";
import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Shell } from "@/components/shell";
import "./globals.css";

export const metadata: Metadata = { title: "CareerPulse AI", description: "What the job ads we collected say about fields, skills, pay and places." };

const setTheme = `try{var t=localStorage.getItem("theme")}catch(e){}document.documentElement.dataset.theme=t||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light")`;

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en" className={GeistSans.variable} suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: setTheme }} /></head><body className="font-sans"><Shell>{children}</Shell></body></html>;
}
