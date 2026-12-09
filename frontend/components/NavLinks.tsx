"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  { href: "/", label: "Accueil" },
  { href: "/trials", label: "Essais" },
  { href: "/reports", label: "Rapports" },
  { href: "/ingest", label: "Importer" },
];

export function NavLinks() {
  const pathname = usePathname();

  return (
    <div className="flex items-center gap-1 overflow-x-auto" aria-label="Navigation principale">
      {links.map(({ href, label }) => {
        const active = href === "/" ? pathname === href : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={`whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              active
                ? "bg-[var(--syn-surface-soft)] text-[var(--syn-accent)]"
                : "text-[var(--syn-muted)] hover:bg-[var(--syn-surface-soft)] hover:text-[var(--syn-text)]"
            }`}
          >
            {label}
          </Link>
        );
      })}
    </div>
  );
}
