import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Search } from "lucide-react";
import { Page } from "@/components/site-header";
import { Portrait } from "@/components/portrait";
import { PartyBadge } from "@/components/party-badge";
import { PEOPLE, SITE, headlineRole, moneyShort, seatLine } from "@/lib/data";
import { cn } from "@/lib/utils";

const norm = (s: string) => s.toLowerCase().normalize("NFKD").replace(/[^a-z0-9 ]/g, "");

export function HomePage() {
  const [q, setQ] = useState("");
  const [chamber, setChamber] = useState<"all" | "house" | "senate">("all");
  const [party, setParty] = useState<string>("all");

  const parties = useMemo(() => {
    const c = new Map<string, number>();
    PEOPLE.forEach((p) => c.set(p.party, (c.get(p.party) ?? 0) + 1));
    return [...c.entries()].sort((a, b) => b[1] - a[1]);
  }, []);

  const list = useMemo(() => {
    const words = norm(q).split(" ").filter(Boolean);
    return PEOPLE.filter((p) => {
      if (chamber !== "all" && p.chamber !== chamber) return false;
      if (party !== "all" && p.party !== party) return false;
      if (!words.length) return true;
      const hay = norm(`${p.name} ${p.party} ${p.electorate ?? ""} ${p.stateFull} ${p.state} ${p.roles.join(" ")}`);
      return words.every((w) => hay.includes(w));
    });
  }, [q, chamber, party]);

  return (
    <Page>
      <h1 className="text-[28px] font-semibold leading-tight">What your federal MPs earn, spend and vote for</h1>
      <p className="mt-1 text-muted">All {SITE.meta.counts.total} members and senators. Straight from the public record, with links.</p>

      <label className="relative mt-5 block">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-5 -translate-y-1/2 text-subtle" aria-hidden />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Name, seat, state or party"
          className="h-12 w-full rounded-lg border border-border bg-surface pl-10 pr-3 text-base shadow-card outline-none focus:border-primary"
          aria-label="Search members and senators"
        />
      </label>

      <div className="mt-3 flex flex-wrap gap-2">
        {(["all", "house", "senate"] as const).map((c) => (
          <Chip key={c} on={chamber === c} onClick={() => setChamber(c)}>
            {c === "all" ? "Everyone" : c === "house" ? "House" : "Senate"}
          </Chip>
        ))}
        <select
          value={party}
          onChange={(e) => setParty(e.target.value)}
          className="h-9 rounded-full border border-border bg-surface px-3 text-sm"
          aria-label="Filter by party"
        >
          <option value="all">All parties</option>
          {parties.map(([p, n]) => (
            <option key={p} value={p}>{p} ({n})</option>
          ))}
        </select>
      </div>

      <p className="mt-4 text-sm text-subtle">{list.length} shown</p>
      <ul className="mt-2 divide-y divide-border overflow-hidden rounded-lg border border-border bg-surface">
        {list.map((p) => {
          const role = headlineRole(p);
          return (
            <li key={p.slug}>
              <Link to={`/p/${p.slug}`} className="flex items-center gap-3 px-3 py-3 text-fg no-underline hover:bg-bg-elevated">
                <Portrait name={p.name} photo={p.photo} party={p.party} size="sm" />
                <div className="min-w-0 flex-1">
                  <div className="truncate font-semibold">{p.name}</div>
                  <div className="truncate text-sm text-muted">{role ?? seatLine(p)}</div>
                </div>
                <div className="hidden text-right sm:block">
                  <div className="text-sm font-semibold">{moneyShort(p.pay.total)}{p.pay.atLeast ? "+" : ""}</div>
                  <div className="text-xs text-subtle">pay a year</div>
                </div>
                <PartyBadge party={p.party} className="shrink-0" />
              </Link>
            </li>
          );
        })}
      </ul>
    </Page>
  );
}

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      onClick={onClick}
      className={cn("h-9 rounded-full border px-4 text-sm", on ? "border-primary bg-primary text-primary-fg" : "border-border bg-surface text-fg")}
    >
      {children}
    </button>
  );
}
