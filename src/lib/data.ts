import raw from "@/data/site.json";
import type { Issue, Person, SiteData } from "./types";

export const SITE = raw as unknown as SiteData;
export const PEOPLE: Person[] = SITE.people;
export const ISSUES: Issue[] = SITE.issues;

const BY_SLUG = new Map(PEOPLE.map((p) => [p.slug, p]));
export const findPerson = (slug: string | undefined) => (slug ? BY_SLUG.get(slug) : undefined);
export const findIssue = (id: string) => ISSUES.find((i) => i.id === id);

export const REPORT_URL: string | undefined = import.meta.env.VITE_REPORT_URL || undefined;

export function money(n: number | null | undefined): string {
  if (n == null) return "—";
  return new Intl.NumberFormat("en-AU", { style: "currency", currency: "AUD", maximumFractionDigits: 0 }).format(n);
}

/** $512k style for the big numbers. */
export function moneyShort(n: number | null | undefined): string {
  if (n == null) return "—";
  if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(n >= 10_000_000 ? 0 : 2)}m`;
  if (n >= 10_000) return `$${Math.round(n / 1000)}k`;
  return money(n);
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function quarterLabel(q: string): string {
  const m = q.match(/^(\d{4})Q0?(\d)$/);
  if (!m) return q;
  const start = (Number(m[2]) - 1) * 3;
  return `${MONTHS[start]}–${MONTHS[start + 2]} ${m[1]}`;
}

export function dateNice(iso: string | undefined | null): string {
  if (!iso) return "";
  const d = new Date(iso.length === 10 ? iso + "T00:00:00" : iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-AU", { day: "numeric", month: "short", year: "numeric" }).format(d);
}

/** "4th Jun 2026, 12:33 PM" -> "4 Jun 2026" */
export function voteDate(when: string | undefined): string {
  if (!when) return "";
  const m = when.match(/(\d+)\w\w (\w+) (\d{4})/);
  return m ? `${m[1]} ${m[2]} ${m[3]}` : when;
}

export function seatLine(p: Person): string {
  return p.chamber === "house" ? `Member for ${p.electorate}, ${p.state}` : `Senator for ${p.stateFull}`;
}

/** The one role worth showing under the name (ministers first, then the biggest paid office). */
export function headlineRole(p: Person): string | null {
  if (p.pay.ministerial) {
    const own = p.roles.find((r) => /^(Prime Minister|Deputy Prime Minister|Treasurer|Attorney-General|Minister for)/.test(r));
    return own ?? p.pay.ministerial.role;
  }
  const lead = p.roles.find((r) =>
    /^(Leader of|Deputy Leader of the Opposition|Speaker|President of the Senate|Manager of Opposition)/.test(r),
  );
  if (lead) return lead;
  const shadow = p.roles.find((r) => /^Shadow (Minister for|Treasurer|Attorney-General)/.test(r));
  if (shadow) return shadow;
  const assist = p.roles.find((r) => /^Assistant Minister/.test(r));
  return assist ?? null;
}

export function partyTone(party: string): string {
  const p = party.toLowerCase();
  if (p.includes("labor")) return "labor";
  if (p.includes("lnp") || p.includes("liberal")) return "liberal";
  if (p.includes("national")) return "national";
  if (p.includes("green")) return "greens";
  if (p.includes("one nation")) return "onenation";
  if (p.includes("katter")) return "katter";
  if (p.includes("centre")) return "centre";
  if (p.includes("united australia")) return "uap";
  if (p.includes("lambie")) return "lambie";
  if (p.includes("voice")) return "voice";
  return "indie";
}

export function photoUrl(photo: string | null): string | null {
  return photo ? `${import.meta.env.BASE_URL}${photo}` : null;
}

export const VOTE_LABEL: Record<string, string> = {
  Yes: "For",
  No: "Against",
  Absent: "Absent",
  "Not in Parliament": "Not in Parliament then",
  "No recorded vote": "No recorded vote",
};
