import { Link, NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";
import { SITE, dateNice } from "@/lib/data";

const nav = ({ isActive }: { isActive: boolean }) =>
  cn("inline-flex h-11 items-center whitespace-nowrap rounded-md px-2 text-sm no-underline sm:px-3 sm:text-[15px]", isActive ? "text-fg font-semibold" : "text-muted hover:text-fg");

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-30 border-b border-border bg-bg/95 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-3xl items-center justify-between gap-2 px-4">
        <Link to="/" className="flex shrink-0 items-center gap-2 text-fg no-underline" aria-label="Pollie Check home">
          <span className="flex size-8 items-center justify-center rounded-[10px] bg-primary text-primary-fg">
            <svg viewBox="0 0 32 32" className="size-5" aria-hidden>
              <path d="M8 16.5 13.2 21.8 24 10.2" fill="none" stroke="currentColor" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
          <span className="whitespace-nowrap font-display text-lg font-semibold tracking-tight">Pollie Check</span>
        </Link>
        <nav className="flex items-center">
          <NavLink to="/" end className={nav}>People</NavLink>
          <NavLink to="/votes" className={nav}>Votes</NavLink>
          <NavLink to="/how-we-check" className={nav}>How we check</NavLink>
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-border">
      <div className="mx-auto max-w-3xl space-y-1 px-4 py-6 text-sm text-muted">
        <p>Public record only. Every fact links to where it came from.</p>
        <p>Data checked {dateNice(SITE.meta.built.slice(0, 10))}. <Link to="/how-we-check">How we check</Link></p>
      </div>
    </footer>
  );
}

export function Page({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <SiteHeader />
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 pb-12 pt-5">{children}</main>
      <SiteFooter />
    </div>
  );
}

/** Small "source" link that sits beside a fact. */
export function Src({ href, label = "source" }: { href: string | null | undefined; label?: string }) {
  if (!href) return null;
  return (
    <a href={href} target="_blank" rel="noreferrer" className="ml-1.5 whitespace-nowrap text-xs font-normal text-subtle underline decoration-dotted underline-offset-2 hover:text-primary">
      {label}
    </a>
  );
}
