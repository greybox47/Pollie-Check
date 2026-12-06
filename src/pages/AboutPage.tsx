import { Page } from "@/components/site-header";
import { REPORT_URL, SITE, dateNice, quarterLabel } from "@/lib/data";

export function AboutPage() {
  const m = SITE.meta;
  const qs = Object.keys(m.quarters).sort();
  return (
    <Page>
      <h1 className="text-[28px] font-semibold leading-tight">How we check</h1>
      <p className="mt-2 text-lg">Nothing here is typed in by hand. A program reads each fact from the official source, saves a copy, and links to it. Then a second set of checks runs before anything goes live.</p>

      <h2 className="mt-7 text-xl font-semibold">Where each fact comes from</h2>
      <ul className="mt-2 list-disc space-y-1.5 pl-5">
        <li><b>Who's in Parliament, party, seat, roles</b> – <a href="https://www.aph.gov.au/Senators_and_Members" target="_blank" rel="noreferrer">Parliament's own pages</a>. Party is shown exactly as Parliament lists it.</li>
        <li><b>Pay</b> – the <a href={m.pay.sources.determination.url} target="_blank" rel="noreferrer">Remuneration Tribunal's 2026 determination</a> and <a href={m.pay.sources.ministerial.url} target="_blank" rel="noreferrer">ministerial salaries report</a>, applied to the roles Parliament lists. If we can't match a role to a rule, we leave it out and say "at least".</li>
        <li><b>Money spent</b> – <a href="https://data.gov.au/data/organization/ipea" target="_blank" rel="noreferrer">IPEA's data files</a> ({qs.map(quarterLabel).join(", ")}). Every quarter links to its file.</li>
        <li><b>Votes</b> – <a href="https://theyvoteforyou.org.au" target="_blank" rel="noreferrer">They Vote For You</a>, which is built from Parliament's Hansard. We read the question the chamber was asked for each vote, so a tick always means "voted for the bill".</li>
        <li><b>Declared interests</b> – the <a href="https://www.aph.gov.au/Senators_and_Members/Members/Register" target="_blank" rel="noreferrer">House register</a> and the <a href="https://www.aph.gov.au/Parliamentary_Business/Committees/Senate/Senators_Interests/Senators_Interests_Register" target="_blank" rel="noreferrer">Senate register</a>. Senators' statements come from the Senate register's own data. House members' statements are read straight from the form each member lodged, table by table, word for word. Three members (Anthony Albanese, Luke Gosling and Bob Katter) lodged scanned or photographed paper, which has no text to read, so we copied those by hand, word for word, and checked every word a second time against a separate machine reading. Their pages say so, give the page of the form for each entry, and show anything crossed out on the form as crossed out. If Parliament replaces one of those forms, the page says so until the new pages are copied.</li>
      </ul>

      <h2 className="mt-7 text-xl font-semibold">What we never do</h2>
      <ul className="mt-2 list-disc space-y-1.5 pl-5">
        <li>Fill in a vote from party lines. If someone was absent, it says absent.</li>
        <li>Show a fact without a source.</li>
        <li>Use words like "lied" or "broken promise". We show what was said and what was done, and you decide.</li>
      </ul>

      <h2 className="mt-7 text-xl font-semibold">Checks before every update</h2>
      <ul className="mt-2 list-disc space-y-1.5 pl-5">
        <li>The member list must match Parliament's exactly.</li>
        <li>Every vote must add up to the official totals, and nobody gets a vote from before they were in that chamber.</li>
        <li>Every link must open, and every interests statement must belong to the right person.</li>
        <li>Every word in a House member's statement tables must make it onto the page; if one is lost, nothing is published.</li>
        <li>If anything fails, the site keeps the last good version.</li>
      </ul>

      <h2 className="mt-7 text-xl font-semibold">How fresh is it?</h2>
      <p className="mt-2">Data last checked {dateNice(m.built.slice(0, 10))}. It refreshes every week.</p>

      <h2 className="mt-7 text-xl font-semibold">Found a mistake?</h2>
      <p className="mt-2">
        {REPORT_URL ? <a href={REPORT_URL} target="_blank" rel="noreferrer">Tell us here</a> : "Tell us through the project's GitHub page"}, with a link to the official source. We fix errors fast and note the fix in the change log.
      </p>
    </Page>
  );
}
