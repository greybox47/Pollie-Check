import { cn } from "@/lib/utils";
import { partyTone } from "@/lib/data";

const TONE: Record<string, string> = {
  labor: "bg-party-labor/12 text-party-labor",
  liberal: "bg-party-liberal/12 text-party-liberal",
  national: "bg-party-national/12 text-party-national",
  greens: "bg-party-greens/12 text-party-greens",
  onenation: "bg-party-onenation/12 text-party-onenation",
  katter: "bg-party-katter/12 text-party-katter",
  centre: "bg-party-centre/12 text-party-centre",
  community: "bg-party-community/12 text-party-community",
  uap: "bg-party-uap/12 text-party-uap",
  lambie: "bg-party-lambie/12 text-party-lambie",
  voice: "bg-party-voice/12 text-party-voice",
  indie: "bg-party-indie/12 text-party-indie",
};

const DOT: Record<string, string> = {
  labor: "bg-party-labor",
  liberal: "bg-party-liberal",
  national: "bg-party-national",
  greens: "bg-party-greens",
  onenation: "bg-party-onenation",
  katter: "bg-party-katter",
  centre: "bg-party-centre",
  community: "bg-party-community",
  uap: "bg-party-uap",
  lambie: "bg-party-lambie",
  voice: "bg-party-voice",
  indie: "bg-party-indie",
};

export function PartyBadge({
  party,
  label,
  className,
}: {
  party: string;
  label?: string;
  className?: string;
}) {
  const tone = partyTone(party);
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium tracking-wide",
        TONE[tone] ?? TONE.indie,
        className,
      )}
    >
      <span className={cn("size-1.5 rounded-full", DOT[tone] ?? DOT.indie)} />
      {label ?? party}
    </span>
  );
}

export function PartyDot({ party, className }: { party: string; className?: string }) {
  const tone = partyTone(party);
  return (
    <span className={cn("inline-block size-2.5 rounded-full", DOT[tone] ?? DOT.indie, className)} />
  );
}
