import { useMemo } from "react";
import { Link } from "react-router-dom";
import { Page, Src } from "@/components/site-header";
import { PartyDot } from "@/components/party-badge";
import { ISSUES, PEOPLE, SITE, voteDate } from "@/lib/data";
import type { Issue } from "@/lib/types";

export function VotesPage() {
  return (
    <Page>
      <h1 className="text-[28px] font-semibold leading-tight">How Parliament voted</h1>
      <p className="mt-1 text-muted">
        {ISSUES.length} big bills. For each one we use the recorded vote that passed it (or, if there wasn't one, the vote on its main idea). Never an amendment.
      </p>
      <div className="mt-5 space-y-4">
        {ISSUES.map((i) => <IssueCard key={i.id} issue={i} />)}
      </div>
      {SITE.pending.length > 0 && (
        <div className="mt-8 rounded-lg border border-dashed border-border p-4 text-sm">
          <h2 className="font-sans text-base font-semibold">Being checked</h2>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-muted">
            {SITE.pending.map((x) => <li key={x.id}><b className="text-fg">{x.short}</b> – {x.why}</li>)}
          </ul>
        </div>
      )}
    </Page>
  );
}

function IssueCard({ issue }: { issue: Issue }) {
  return (
    <article className="rounded-lg border border-border bg-surface p-4 shadow-card">
      <div className="text-xs font-medium uppercase tracking-wide text-subtle">{issue.topic}</div>
      <h2 className="mt-0.5 font-sans text-lg font-semibold">{issue.short}</h2>
      <p className="mt-1 text-[15px]">{issue.plain} <Src href={issue.aphUrl} label="the bill" /></p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Chamber issue={issue} chamber="house" />
        <Chamber issue={issue} chamber="senate" />
      </div>
    </article>
  );
}

function Chamber({ issue, chamber }: { issue: Issue; chamber: "house" | "senate" }) {
  const div = issue[chamber].divisions[0];
  const byParty = useMemo(() => {
    if (!div) return [];
    const m = new Map<string, { yes: number; no: number; absent: number }>();
    for (const p of PEOPLE) {
      const v = p.votes[issue.id];
      if (!v || v.division !== div.id) continue;
      const row = m.get(p.party) ?? { yes: 0, no: 0, absent: 0 };
      if (v.vote === "Yes") row.yes++;
      else if (v.vote === "No") row.no++;
      else if (v.vote === "Absent") row.absent++;
      m.set(p.party, row);
    }
    return [...m.entries()].sort((a, b) => b[1].yes + b[1].no + b[1].absent - (a[1].yes + a[1].no + a[1].absent));
  }, [div, issue.id]);
  const name = chamber === "house" ? "House" : "Senate";
  if (!div) {
    return (
      <div className="rounded-md bg-bg-elevated p-3 text-sm">
        <div className="font-semibold">{name}</div>
        <p className="text-muted">{issue[chamber].note ?? "No recorded vote."}</p>
      </div>
    );
  }
  return (
    <div className="rounded-md bg-bg-elevated p-3 text-sm">
      <div className="flex items-baseline justify-between">
        <span className="font-semibold">{name}</span>
        <span className="text-xs text-subtle">{voteDate(div.when)}</span>
      </div>
      <div className="mt-1 text-base"><b className="text-ok">{div.yes} for</b> · <b className="text-danger">{div.no} against</b> · <span className="text-muted">{div.absent} absent</span></div>
      <div className="text-xs text-subtle">{div.stage}</div>
      <ul className="mt-2 space-y-0.5">
        {byParty.map(([party, r]) => (
          <li key={party} className="flex items-center gap-2">
            <PartyDot party={party} />
            <span className="flex-1">{party}</span>
            <span className="tabular-nums">
              {[r.yes > 0 && <span key="y" className="text-ok">{r.yes} for</span>,
                r.no > 0 && <span key="n" className="text-danger">{r.no} against</span>,
                r.absent > 0 && <span key="a" className="text-subtle">{r.absent} absent</span>]
                .filter(Boolean)
                .flatMap((el, i) => (i ? [<span key={`s${i}`} className="text-subtle"> · </span>, el] : [el]))}
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-1 text-xs text-subtle">Party lines show people in Parliament today. The official record lists everyone who voted.</p>
      <a href={div.url} target="_blank" rel="noreferrer" className="mt-1 inline-block text-sm">Official vote record</a>
    </div>
  );
}

export function VotesLink() {
  return <Link to="/votes">See how every party voted</Link>;
}
