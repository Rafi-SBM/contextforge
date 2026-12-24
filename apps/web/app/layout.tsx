import type { Metadata } from "next";
import "./globals.css";
import "./realistic.css";

export const metadata: Metadata = {
  title: "ContextForge Operations",
  description: "Inspect reconstructive memory runs and evaluation modes.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: `try { const theme = localStorage.getItem("contextforge-theme"); if (theme === "dark" || theme === "light") document.documentElement.dataset.theme = theme; } catch (_) {}` }} /></head><body>{children}</body></html>;
}
