import { useState } from "react";
import { cn } from "@/lib/utils";
import { partyTone, photoUrl } from "@/lib/data";

const TONE_BG: Record<string, string> = {
  labor: "bg-party-labor/15 text-party-labor",
  liberal: "bg-party-liberal/15 text-party-liberal",
  national: "bg-party-national/15 text-party-national",
  greens: "bg-party-greens/15 text-party-greens",
  onenation: "bg-party-onenation/15 text-party-onenation",
  katter: "bg-party-katter/15 text-party-katter",
  centre: "bg-party-centre/15 text-party-centre",
  community: "bg-party-community/15 text-party-community",
  uap: "bg-party-uap/15 text-party-uap",
  lambie: "bg-party-lambie/15 text-party-lambie",
  voice: "bg-party-voice/15 text-party-voice",
  indie: "bg-party-indie/15 text-party-indie",
};

function initials(name: string): string {
  const parts = name.replace(/'/g, "").split(/\s+/).filter(Boolean);
  const first = parts[0]?.[0] ?? "";
  const last = parts.length > 1 ? parts[parts.length - 1][0] : "";
  return (first + last).toUpperCase();
}

export function Portrait({
  name,
  photo,
  party,
  size = "md",
  className,
  eager = false,
}: {
  name: string;
  photo: string | null;
  party: string;
  size?: "sm" | "md" | "lg";
  className?: string;
  eager?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  const dim = size === "lg" ? "size-28" : size === "sm" ? "size-11" : "size-16";
  const radius = size === "lg" ? "rounded-xl" : size === "sm" ? "rounded-md" : "rounded-lg";
  const src = photoUrl(photo);
  const showImg = Boolean(src) && !failed;
  const tone = partyTone(party);

  return (
    <div
      className={cn(
        "relative shrink-0 overflow-hidden bg-bg-elevated outline outline-1 -outline-offset-1 outline-fg/10",
        dim,
        radius,
        className,
      )}
    >
      {showImg ? (
        <img
          src={src ?? ""}
          alt=""
          referrerPolicy="no-referrer"
          loading={eager ? "eager" : "lazy"}
          decoding="async"
          className="size-full object-cover object-top"
          onError={() => setFailed(true)}
        />
      ) : (
        <div
          className={cn(
            "flex size-full items-center justify-center font-display font-medium",
            size === "lg" ? "text-3xl" : size === "sm" ? "text-sm" : "text-lg",
            TONE_BG[tone] ?? TONE_BG.indie,
          )}
        >
          {initials(name)}
        </div>
      )}
    </div>
  );
}
