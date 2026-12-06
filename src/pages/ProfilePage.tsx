import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Check, ChevronDown, Minus, X } from "lucide-react";
import { Page, Src } from "@/components/site-header";
import { Portrait } from "@/components/portrait";
import { PartyBadge } from "@/components/party-badge";
import {
  ISSUES, PEOPLE, SITE, VOTE_LABEL, findPerson, headlineRole, money, moneyShort, quarterLabel, seatLine, voteDate,
} from "@/lib/data";
import type { InterestCat, InterestEntry, InterestFile, Issue, Transcription, Person, PersonVote } from "@/lib/types";
import { cn } from "@/lib/utils";

export function ProfilePage() {
  const { slug } = useParams();
  const p = findPerson(slug);
  useEffect(() => {
    if (p) document.title = `${p.name} – Pollie Check`;
  }, [p]);
  if (!p) {
    return (
      <Page>
        <p>We couldn't find that person. <Link to="/">Back to everyone</Link></p>
      </Page>
    );
  }
  return (
    <Page>
      <Header p={p} />
      <BigNumbers p={p} />
      <Votes p={p} />
      <div className="mt-8 space-y-3">
        <Section title="Pay – how it's worked out"><PayDetail p={p} /></Section>
        <Section title="Money spent – by quarter"><SpendDetail p={p} /></Section>
        <Section title="Declared interests" hint={interestsHint(p)}><Interests p={p} /></Section>
        <Section title="Super"><SuperDetail p={p} /></Section>
        <Section title="Where every fact comes from"><Sources p={p} /></Section>
      </div>
    </Page>
  );
}

function Header({ p }: { p: Person }) {
  const role = headlineRole(p);
  return (
    <div className="flex items-center gap-4">
      <Portrait name={p.name} photo={p.photo} party={p.party} size="lg" eager />
      <div className="min-w-0">
        <h1 className="text-[28px] font-semibold leading-tight">{p.name}</h1>
        <div className="mt-1 flex flex-wrap items-center gap-2">
          <PartyBadge party={p.party} label={p.partyFull} />
        </div>
        <p className="mt-1 text-muted">{seatLine(p)}<Src href={p.aph.url} /></p>
        {role && <p className="font-medium">{role}</p>}
      </div>
    </div>
  );
}

function BigNumbers({ p }: { p: Person }) {
  const qs = p.expenses.quarters;
  const spent = p.expenses.last12 ?? (qs.length ? qs.reduce((a, q) => a + q.total, 0) : null);
  const spentLabel = p.expenses.last12 != null
    ? "spent in the last 12 months reported"
    : qs.length ? `spent in ${qs.length} quarter${qs.length > 1 ? "s" : ""} reported` : "no spending reported yet";
  const year = p.super.firstElected;
  return (
    <div className="mt-5 grid grid-cols-3 gap-2">
      <Big value={`${moneyShort(p.pay.total)}${p.pay.atLeast ? "+" : ""}`} label={p.pay.atLeast ? "pay a year, at least" : "pay a year"} />
      <Big value={moneyShort(spent)} label={spentLabel} />
      <Big value={year ? String(year) : "—"} label="first elected" />
    </div>
  );
}

function Big({ value, label }: { value: string; label: string }) {
  return (
    <div className="rounded-lg border border-border bg-surface p-3 text-center shadow-card">
      <div className="font-display text-2xl font-semibold leading-none sm:text-3xl">{value}</div>
      <div className="mt-1.5 text-xs leading-snug text-muted">{label}</div>
    </div>
  );
}

// ---------------------------------------------------------------- votes
function VoteIcon({ v }: { v: string }) {
  if (v === "Yes") return <span className="flex size-7 items-center justify-center rounded-full bg-ok text-white"><Check className="size-4" strokeWidth={3} /></span>;
  if (v === "No") return <span className="flex size-7 items-center justify-center rounded-full bg-danger text-white"><X className="size-4" strokeWidth={3} /></span>;
  if (v === "Absent") return <span className="flex size-7 items-center justify-center rounded-full bg-subtle/30 text-muted"><Minus className="size-4" strokeWidth={3} /></span>;
  return <span className="flex size-7 items-center justify-center rounded-full border border-dashed border-border text-subtle">·</span>;
}

function Votes({ p }: { p: Person }) {
  const [all, setAll] = useState(false);
  const rows = ISSUES.map((i) => ({ issue: i, v: p.votes[i.id] })).filter((r) => r.v);
  const shown = all ? rows : rows.slice(0, 8);
  return (
    <section className="mt-7">
      <h2 className="text-xl font-semibold">How {p.name.split(" ")[0]} voted</h2>
      <p className="text-sm text-muted">Tap a bill to see the vote, the question asked and the official record.</p>
      <ul className="mt-3 divide-y divide-border overflow-hidden rounded-lg border border-border bg-surface">
        {shown.map(({ issue, v }) => <VoteRow key={issue.id} issue={issue} v={v} />)}
      </ul>
      {rows.length > 8 && (
        <button onClick={() => setAll(!all)} className="mt-2 h-11 w-full rounded-lg border border-border text-sm font-medium">
          {all ? "Show fewer" : `Show all ${rows.length}`}
        </button>
      )}
    </section>
  );
}

function VoteRow({ issue, v }: { issue: Issue; v: PersonVote }) {
  const [open, setOpen] = useState(false);
  const div = issue[v.chamber]?.divisions.find((d) => d.id === v.division) ?? issue[v.chamber]?.divisions[0];
  const label = VOTE_LABEL[v.vote] ?? v.vote;
  return (
    <li>
      <button onClick={() => setOpen(!open)} className="flex w-full items-center gap-3 px-3 py-3 text-left" aria-expanded={open}>
        <VoteIcon v={v.vote} />
        <div className="min-w-0 flex-1">
          <div className="font-medium leading-snug">{issue.short}</div>
          <div className="text-xs text-subtle">
            <span className={cn("font-semibold", v.vote === "Yes" && "text-ok", v.vote === "No" && "text-danger")}>{label}</span>
            {div && v.vote !== "No recorded vote" ? ` · ${v.chamber === "house" ? "House" : "Senate"} · ${voteDate(div.when)}` : ""}
          </div>
        </div>
        <ChevronDown className={cn("size-5 shrink-0 text-subtle transition", open && "rotate-180")} />
      </button>
      {open && (
        <div className="space-y-2 bg-bg-elevated px-4 py-3 text-sm">
          <p>{issue.plain} <Src href={issue.aphUrl} label="the bill" /></p>
          {div ? (
            <>
              <p className="text-muted">
                <b className="text-fg">{div.stage}</b>, {voteDate(div.when)}.{" "}
                {div.question ? <>The question: “{div.question.replace(/^The question (before the (House|Senate) )?(now )?is (now )?/i, "").replace(/\.$/, "")}”. </> : null}
                Result: {div.yes} for, {div.no} against{div.outcome ? ` (${div.outcome.toLowerCase()})` : ""}.
              </p>
              <p className="flex flex-wrap gap-x-4 gap-y-1">
                <a href={div.url} target="_blank" rel="noreferrer">Official vote record</a>
                {div.debate && <a href={div.debate} target="_blank" rel="noreferrer">The debate (Hansard)</a>}
              </p>
            </>
          ) : (
            <p className="text-muted">{issue[v.chamber]?.note ?? "No recorded vote in this chamber."}</p>
          )}
        </div>
      )}
    </li>
  );
}

// ---------------------------------------------------------------- details
function Section({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  return (
    <details className="group rounded-lg border border-border bg-surface shadow-card">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 px-4 py-3">
        <span>
          <span className="block font-semibold">{title}</span>
          {hint && <span className="block text-sm font-normal text-muted">{hint}</span>}
        </span>
        <ChevronDown className="size-5 shrink-0 text-subtle transition group-open:rotate-180" />
      </summary>
      <div className="border-t border-border px-4 py-3 text-[15px]">{children}</div>
    </details>
  );
}

function Row({ label, value, src, sub }: { label: React.ReactNode; value: React.ReactNode; src?: string; sub?: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 py-1.5">
      <div>
        <div>{label}</div>
        {sub && <div className="text-xs text-subtle">{sub}</div>}
      </div>
      <div className="whitespace-nowrap text-right font-semibold">{value}<Src href={src} /></div>
    </div>
  );
}

function PayDetail({ p }: { p: Person }) {
  const s = SITE.meta.pay.sources;
  const pay = p.pay;
  return (
    <div>
      <Row label="Base pay (every MP and senator)" value={money(pay.base)} src={s.determination.url} sub="Remuneration Tribunal, section 7" />
      {pay.ministerial && (
        <Row label={`${pay.ministerial.role} (+${pay.ministerial.pct}% of base)`} value={`+ ${money(pay.ministerial.amount)}`} src={s.ministerial.url} sub="Ministers' extra pay – Tribunal's ministerial salaries report" />
      )}
      {pay.officeHolder && (
        <Row
          label={`${pay.officeHolder.role} (+${pay.officeHolder.pct}% of base)`}
          value={`+ ${money(pay.officeHolder.amount)}`}
          src={s.determination.url}
          sub={pay.officeHolder.note ?? `Extra pay for this role – Tribunal, ${pay.officeHolder.clause}`}
        />
      )}
      <div className="mt-1 flex justify-between border-t border-border pt-2 text-lg font-semibold">
        <span>Total pay a year</span>
        <span>{pay.atLeast ? "at least " : ""}{money(pay.total)}</span>
      </div>
      {pay.unconfirmedRoles.length > 0 && (
        <p className="mt-2 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Not counted, because we can't confirm the extra pay from the official rules yet: {pay.unconfirmedRoles.join("; ")}.
        </p>
      )}
      <div className="mt-3 border-t border-border pt-2">
        <Row
          label="Electorate allowance (on top of pay)"
          value={money(pay.electorateAllowance.amount)}
          src={s.determination.url}
          sub={<>{pay.electorateAllowance.basis}. Tribunal, {pay.electorateAllowance.clause}.{pay.electorateAllowance.areaSource ? <Src href={pay.electorateAllowance.areaSource} label="area source" /> : null}</>}
        />
      </div>
    </div>
  );
}

/** Plain names for IPEA's top-level categories, worded from IPEA's own explanatory notes
 *  (https://www.ipea.gov.au/node/102297). The IPEA name is always shown underneath. */
const SPEND_PLAIN: Record<string, string> = {
  "Scheduled Commercial Transport": "Flights, trains, buses and ferries",
  "Unscheduled Commercial Transport": "Taxis, hire cars and charters",
  "Other Car Costs": "Government cars and parking",
  "Travel Allowance": "Allowance for nights away",
  "International Travel": "Overseas trips",
  "Office Facilities": "Office premises",
  "Office Administration": "Office running costs",
  "Telecommunications": "Phone and internet",
  "Family or Nominee Travel": "Family travel",
  "Employee Travel": "Staff travel",
};

function SpendDetail({ p }: { p: Person }) {
  const qs = p.expenses.quarters;
  if (!qs.length) return <p className="text-muted">No spending reported for this person in the last four quarters IPEA has published. <Src href={SITE.meta.ipeaPage} label="IPEA" /></p>;
  const max = Math.max(...qs.map((q) => q.total));
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">Tap a quarter to see what it was spent on. Office and travel costs paid for this person's office, as reported by the Independent Parliamentary Expenses Authority (IPEA). Staff travel is included; staff wages are not.</p>
      {[...qs].sort((a, b) => b.q.localeCompare(a.q)).map((q, i) => {
        const f = SITE.meta.quarters[q.q];
        const cats = Object.entries(q.cats).sort((a, b) => b[1] - a[1]);
        return (
          <details key={q.q} className="group/q" open={i === 0}>
            <summary className="cursor-pointer list-none">
              <div className="flex items-center justify-between gap-2 text-sm">
                <span>{quarterLabel(q.q)}</span>
                <span className="font-semibold">{money(q.total)}<Src href={f?.file} label="data file" /></span>
              </div>
              <div className="mt-1 h-2.5 rounded-full bg-bg-elevated">
                <div className="h-2.5 rounded-full bg-primary" style={{ width: `${Math.max(2, (q.total / max) * 100)}%` }} />
              </div>
              <span className="mt-1 inline-flex items-center gap-1 text-sm font-medium text-primary">
                <span className="group-open/q:hidden">Show breakdown</span>
                <span className="hidden group-open/q:inline">Hide</span>
                <ChevronDown className="size-4 shrink-0 transition group-open/q:rotate-180" />
              </span>
            </summary>
            <div className="mt-2 rounded-md bg-bg-elevated px-3 py-2 text-sm">
              {cats.map(([c, v]) => (
                <div key={c} className="flex items-start justify-between gap-3 py-1">
                  <span>
                    <span className="block">{SPEND_PLAIN[c] ?? c}</span>
                    {SPEND_PLAIN[c] && <span className="block text-xs text-subtle">IPEA: {c}</span>}
                  </span>
                  <span className="shrink-0">{money(v)}</span>
                </div>
              ))}
              {q.repaid > 0 && <div className="flex justify-between py-0.5 text-ok"><span>Paid back</span><span>{money(q.repaid)}</span></div>}
            </div>
          </details>
        );
      })}
      <p className="text-xs text-subtle">IPEA office code {p.expenses.office}. Look it up yourself on <a href={SITE.meta.ipeaPage} target="_blank" rel="noreferrer">IPEA's site</a>.</p>
    </div>
  );
}

const WHO: Record<string, string> = { partner: "Partner", children: "Children" };

function dayLabel(d?: string | null) {
  if (!d || !/^\d{4}-\d{2}-\d{2}/.test(d)) return "";
  const [y, m, day] = d.slice(0, 10).split("-").map(Number);
  return `${day} ${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1]} ${y}`;
}

/** One line for the closed section: "1 property · 3 accounts · 2 gifts …" */
export function interestsHint(p: Person) {
  const it = p.interests;
  if (!it) return "Not found on the register yet";
  if (it.kind === "house-scanned") return "Scanned paper form – open the original";
  const c = (it.counts ?? []).filter((x) => x[1] > 0);
  if (!c.length) return it.counts?.length ? "Only a partner's or children's entries" : "Nothing declared";
  const parts = c.map(([, n, one, many]) => `${n} ${n === 1 ? one : many}`);
  const line = parts.slice(0, 4).join(" · ") + (parts.length > 4 ? ` · +${parts.length - 4} more` : "");
  return it.kind === "house-transcribed" && it.formChanged ? `${line} · form updated since we copied it` : line;
}

function Interests({ p }: { p: Person }) {
  const it = p.interests;
  const [data, setData] = useState<InterestFile | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (it?.file) {
      fetch(`${import.meta.env.BASE_URL}${it.file}`).then((r) => r.json()).then(setData).catch(() => setFailed(true));
    }
  }, [it]);
  if (!it) return <p className="text-muted">We couldn't find this person's statement on the official register yet.</p>;
  const first = p.name.split(" ")[0];
  if (it.kind === "house-scanned" || it.kind === "house-pdf") {
    return (
      <div className="space-y-2">
        <p>
          {it.kind === "house-scanned"
            ? `${first} lodged a scanned paper form, so we can't list it word for word without retyping it. Read the original here:`
            : `Read ${first}'s official statement here:`}
        </p>
        <a href={it.url} target="_blank" rel="noreferrer" className="inline-flex h-11 items-center rounded-lg bg-primary px-4 font-medium text-primary-fg no-underline">Open the official statement</a>
        <p className="text-xs text-subtle">Last updated on the register: {it.updated}.</p>
      </div>
    );
  }
  if (failed) return <p className="text-muted">Couldn't load the list. <a href={it.url} target="_blank" rel="noreferrer">Open the official statement</a>.</p>;
  if (!data) return <p className="text-muted">Loading…</p>;
  const cats = data.cats;
  const tr = data.transcription;
  return (
    <div className="space-y-4">
      {tr && <CopiedNote tr={tr} url={it.url} first={first} />}
      {cats.length === 0 ? (
        <p>Nothing declared.</p>
      ) : (
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {cats.map((c) => (
            <a key={c.key} href={`#int-${c.key}`} onClick={(e) => { e.preventDefault(); document.getElementById(`int-${c.key}`)?.scrollIntoView({ behavior: "smooth", block: "start" }); }}
              className="rounded-lg border border-border px-3 py-2 text-inherit no-underline hover:bg-bg-elevated">
              <div className="font-display text-2xl font-semibold leading-none">{c.count}</div>
              <div className="mt-1 text-sm leading-tight">{c.label}</div>
              {c.others.length > 0 && <div className="text-xs text-subtle">+ {c.others.map((w) => WHO[w]?.toLowerCase()).join(" & ")}'s</div>}
            </a>
          ))}
        </div>
      )}
      <p className="text-xs text-subtle">
        Counts are {data.kind !== "senate" ? `${first}'s own entries that are still current` : "the entries still current"}{tr ? ", not counting anything crossed out on the form" : ""}. {tr ? "Copied by hand, word for word, from the official statement" : "Taken word for word from the official statement"}
        {" "}(register last updated {/^\d{4}-/.test(it.updated) ? dayLabel(it.updated) : it.updated}{it.read ? `, read ${dayLabel(it.read)}` : ""}).<Src href={it.url} label="official statement" />
      </p>
      {cats.map((c) => <InterestList key={c.key} c={c} />)}
    </div>
  );
}

/** For the few statements Parliament only has as pictures of paper pages: say plainly that we copied it
 *  by hand, how it was checked, anything odd on the form, and whether the form has changed since. */
function CopiedNote({ tr, url, first }: { tr: Transcription; url: string; first: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={cn("rounded-lg border px-3 py-2 text-sm", tr.formChanged ? "border-danger bg-danger/10" : "border-border bg-bg-elevated")}>
      {tr.formChanged && (
        <p className="mb-1 font-medium">
          Parliament has replaced this form since we copied it on {dayLabel(tr.copied)}. Anything {first} added after that may be missing here – <a href={url} target="_blank" rel="noreferrer">check the original</a>.
        </p>
      )}
      <p>
        Parliament only has {first}'s statement as pictures of paper pages, not text. We copied all {tr.pages} pages by hand, word for word, and checked every word a second time.
        <Src href={tr.copiedFrom} label="original form" />
      </p>
      <button onClick={() => setOpen(!open)} className="mt-1 min-h-11 text-sm font-medium text-primary">
        {open ? "Hide notes on the form" : `Notes on the form (${tr.notes.length})`}
      </button>
      {open && (
        <div className="space-y-2 pb-1">
          <ul className="list-disc space-y-1 pl-5">
            {tr.notes.map((n, i) => <li key={i}>{n}</li>)}
          </ul>
          <p className="text-xs text-subtle">How it was copied: {tr.how} How it was checked: {tr.checked} Copied {dayLabel(tr.copied)}. Each entry shows the page of the form it is on.</p>
        </div>
      )}
    </div>
  );
}

/** Long entries (some members write paragraphs) show the first lines, with "more" to open the rest. */
function LongText({ t, className }: { t: string; className?: string }) {
  const [open, setOpen] = useState(false);
  const long = t.length > 170 || t.split("\n").length > 3;
  if (!long || open) return <span className={cn("whitespace-pre-line [overflow-wrap:anywhere]", className)}>{t}</span>;
  const cut = t.split("\n").slice(0, 3).join("\n").slice(0, 150).replace(/\s+\S*$/, "");
  return (
    <span className={cn("whitespace-pre-line [overflow-wrap:anywhere]", className)}>
      {cut}…{" "}
      <button onClick={() => setOpen(true)} className="font-medium text-primary">more</button>
    </span>
  );
}

/** The small grey line after an entry: when it was added or removed, and how it appears on the form. */
function entryMeta(e: InterestEntry): string[] {
  const m: string[] = [];
  if (e.crossed) m.push("crossed out on the form");
  if (e.hand) m.push("handwritten");
  if (e.src === "added") m.push(`added ${dayLabel(e.date) || "later"}`);
  if (e.removed && e.src !== "removal") m.push(`removed ${dayLabel(e.removed)}`.trim());
  if (e.src === "removal" && dayLabel(e.removed)) m.push(dayLabel(e.removed));
  if (e.asWritten) m.push("shown as written on the form");
  if (e.unsure) m.push("heading taken from the form's layout");
  if (e.page != null) m.push(`page ${e.page}`);
  return m;
}

function InterestList({ c }: { c: InterestCat }) {
  const [all, setAll] = useState(false);
  const order = (e: InterestEntry) => (e.who === "partner" ? 1 : e.who === "children" ? 2 : 0);
  const ents = [...c.entries].sort((a, b) => order(a) - order(b));
  const shown = all ? ents : ents.slice(0, 6);
  return (
    <div id={`int-${c.key}`} className="scroll-mt-20">
      <h3 className="font-sans text-sm font-semibold">{c.label}</h3>
      <ul className="mt-1 space-y-1 text-sm">
        {shown.map((e, i) => (
          <li key={i} className="flex gap-2">
            <span className="mt-[7px] size-1.5 shrink-0 rounded-full bg-subtle" aria-hidden />
            <div className="min-w-0">
              {e.who && WHO[e.who] && <span className="mr-1.5 rounded bg-bg-elevated px-1.5 py-0.5 text-xs text-muted">{WHO[e.who]}</span>}
              {e.src === "removal" ? (
                <span className="text-muted">Removed: <span className="whitespace-pre-line">{e.t}</span></span>
              ) : (
                <LongText t={e.t} className={cn((e.removed || e.crossed) && "text-muted line-through")} />
              )}
              <span className="ml-1.5 text-xs text-subtle">{entryMeta(e).join(" · ")}</span>
            </div>
          </li>
        ))}
      </ul>
      {ents.length > 6 && (
        <button onClick={() => setAll(!all)} className="mt-1 min-h-11 text-sm font-medium text-primary">
          {all ? "Show fewer" : `Show all ${ents.length}`}
        </button>
      )}
    </div>
  );
}

function SuperDetail({ p }: { p: Person }) {
  const s = p.super;
  const R = SITE.meta.super;
  const url = (k: string) => R.sources[k]?.url;
  const record = s.firstElected
    ? <p className="mt-3 text-xs text-subtle">First elected {s.firstElected}.<Src href={s.firstElectedSource === "aph" ? p.aph.url : s.firstElectedSource} label="service record" /></p>
    : null;
  if (s.scheme === "PCSS" && s.pcss) {
    const c = s.pcss;
    const onIt = PEOPLE.filter((x) => x.super.scheme === "PCSS").length;
    const H = R.pcss;
    return (
      <div>
        {c.pension != null ? (
          <SuperHeadline value={`${money(c.pension)} a year, for life`} label="their pension when they leave Parliament, at today's rates" />
        ) : (
          <SuperHeadline value="Pension for life" label="their pension depends on exact years served" />
        )}
        <ul className="mt-3 space-y-2">
          <Perk term="Old pension scheme">Closed to new MPs in 2004. Only {onIt} of the {PEOPLE.length} people in Parliament now are on it.<Src href={url(R.psa2004.source)} label="Finance" /></Perk>
          {c.pensionPct != null && (
            <Perk term="How much">
              {c.pensionPct}% of MPs' super salary of {money(c.superSalary)}. That's the most it pays, reached after {H.pension_pct.max_at_years} years.
              <Src href={url(H.pension_pct.source)} label={`Handbook para ${H.pension_pct.para}`} />
              <span className="block text-xs text-subtle">
                Super salary = their {money(SITE.meta.pay.base)} base pay minus {money(H.excluded_portion_of_base.amount)} the Tribunal leaves out for this scheme.
                <Src href={url(H.excluded_portion_of_base.source)} label={`Tribunal ${H.excluded_portion_of_base.clause}`} />
              </span>
            </Perk>
          )}
          <Perk term="Keeps growing">Rises whenever MPs' super salary rises. The Tribunal sets it along with their pay.<Src href={url(H.indexed.source)} label={`Handbook para ${H.indexed.para}`} /></Perk>
          <Perk term="When">{c.anyAge ? "Can start straight away, at any age." : `Can start from age ${H.any_age_if_joined_before.otherwise_age}.`}<Src href={url(H.any_age_if_joined_before.source)} label={`Handbook para ${H.any_age_if_joined_before.para}`} /></Perk>
          {c.lumpSumNow && (
            <Perk term="Cash option">
              Can swap up to half the pension for a lump sum: up to {money(c.lumpSumNow.amount)} if they left now{c.lumpSumNow.factor < H.lump_sum.factor_to_65 ? ` (smaller than for younger members, because they're over 65)` : ""}.
              <Src href={url(H.lump_sum.source)} label={`Handbook para ${H.lump_sum.para}`} />
            </Perk>
          )}
          <Perk term="Partner">If they die, their partner gets {H.spouse_share.fraction} of the pension for life.<Src href={url(H.spouse_share.source)} label={`Handbook para ${H.spouse_share.para}`} /></Perk>
          <Perk term="Ministers get more">Every year as a minister or in another paid office adds an extra pension ({H.office_pension.pct_per_year}% of that job's extra pay per year, up to {H.office_pension.cap_pct}%). Not included above.<Src href={url(H.office_pension.source)} label={`Handbook para ${H.office_pension.para}`} /></Perk>
          <Perk term="What they pay in">{c.contributionPct}% of their super salary: {money(c.contribution)} a year{c.holdsPaidOffice ? ", plus more on their extra pay" : ""}.<Src href={url(H.member_contribution_pct.source)} label={`Handbook para ${H.member_contribution_pct.para}`} /></Perk>
        </ul>
        {record}
      </div>
    );
  }
  if ((s.scheme === "PSA2004" || s.scheme === "BOTH") && s.psa) {
    const a = s.psa;
    const amount = `${a.atLeast ? "at least " : ""}${money(a.amount)} a year`;
    return (
      <div>
        <SuperHeadline
          value={amount}
          label={s.scheme === "BOTH" && s.returned ? `paid into their super by taxpayers since they came back in ${s.returned}, on top of their pay` : "paid into their super by taxpayers, on top of their pay"}
        />
        <div className="mt-3 space-y-2 text-sm">
          <RateBar label="MPs and senators" pct={a.ratePct} max={a.ratePct} strong src={url(R.psa2004.source)} />
          <RateBar label="Legal minimum for other workers" pct={R.sg.rate_pct} max={a.ratePct} src={url(R.sg.source)} />
        </div>
        <ul className="mt-3 space-y-2">
          <Perk term="Counted on">Their whole pay{a.salary > SITE.meta.pay.base ? ", including the extra for their role" : ""}: {a.ratePct}% of {a.atLeast ? "at least " : ""}{money(a.salary)}.<Src href={url(R.psa2004.source)} label="Finance" /></Perk>
          <Perk term="Type">An ordinary super account in a fund they choose. No parliamentary pension.<Src href={url(R.psa2004.source)} label="Finance" /></Perk>
          <Perk term="Same as">Federal public servants in PSSap also get {R.public_service.rate_pct}%.<Src href={url(R.public_service.source)} label="CSC" /></Perk>
          {s.scheme === "BOTH" && (
            <Perk term="Two schemes">Their first stint, from {s.firstElected}, was under the old pension scheme. If that earned them a pension, it's paused while they're back in Parliament.<Src href={url(R.psa2004.source)} label="Finance" /></Perk>
          )}
        </ul>
        {record}
      </div>
    );
  }
  return <p className="text-muted">{s.text}<Src href={p.aph.url} label="service record" /></p>;
}

function SuperHeadline({ value, label }: { value: string; label: string }) {
  return (
    <div>
      <div className="font-display text-2xl font-semibold leading-tight sm:text-3xl">{value}</div>
      <div className="text-sm text-muted">{label}</div>
    </div>
  );
}

function RateBar({ label, pct, max, strong, src }: { label: string; pct: number; max: number; strong?: boolean; src?: string }) {
  return (
    <div>
      <div className="flex justify-between">
        <span>{label}</span>
        <span className="whitespace-nowrap font-semibold">{pct}% of pay<Src href={src} /></span>
      </div>
      <div className="mt-1 h-2.5 rounded-full bg-bg-elevated">
        <div className={cn("h-2.5 rounded-full", strong ? "bg-primary" : "bg-subtle/50")} style={{ width: `${(pct / max) * 100}%` }} />
      </div>
    </div>
  );
}

function Perk({ term, children }: { term: string; children: React.ReactNode }) {
  return (
    <li className="leading-snug">
      <span className="font-semibold">{term}: </span>
      {children}
    </li>
  );
}

function Sources({ p }: { p: Person }) {
  return (
    <ul className="list-disc space-y-1 pl-5 text-sm">
      <li><a href={p.aph.url} target="_blank" rel="noreferrer">Parliament's page for {p.name}</a> – name, party, seat, roles (checked {p.aph.checked})</li>
      <li><a href={SITE.meta.pay.sources.determination.url} target="_blank" rel="noreferrer">Remuneration Tribunal determination 2026</a> and <a href={SITE.meta.pay.sources.ministerial.url} target="_blank" rel="noreferrer">ministerial salaries report</a> – pay rules</li>
      <li><a href={SITE.meta.ipeaPage} target="_blank" rel="noreferrer">IPEA expenses</a> – spending (data files on data.gov.au, linked on each quarter)</li>
      <li>Votes – <a href="https://theyvoteforyou.org.au" target="_blank" rel="noreferrer">They Vote For You</a>, built from Hansard. Each vote links to its own record.</li>
      {p.interests && <li><a href={p.interests.url} target="_blank" rel="noreferrer">Official register of interests</a></li>}
      <li>Super – <a href={SITE.meta.super.sources.psa2004.url} target="_blank" rel="noreferrer">Department of Finance</a>, <a href={SITE.meta.super.sources.pcss_handbook.url} target="_blank" rel="noreferrer">PCSS Handbook</a>, Tribunal determination Part 6, and the <a href={SITE.meta.super.sources.sg.url} target="_blank" rel="noreferrer">ATO</a> for the 12% minimum</li>
    </ul>
  );
}
