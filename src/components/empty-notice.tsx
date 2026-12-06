import type { ReactNode } from "react";
import { ExternalLink } from "lucide-react";

export function EmptyNotice({
  children,
  href,
  linkLabel,
}: {
  children: ReactNode;
  href?: string;
  linkLabel?: string;
}) {
  return (
    <div className="rounded-lg bg-bg-elevated px-4 py-4">
      <p className="text-sm leading-relaxed text-muted">{children}</p>
      {href ? (
        <a
          href={href}
          target="_blank"
          rel="noreferrer"
          className="mt-3 inline-flex h-11 items-center gap-1.5 text-sm font-medium text-primary hover:underline"
        >
          {linkLabel ?? "Official source"}
          <ExternalLink className="size-3.5" />
        </a>
      ) : null}
    </div>
  );
}
