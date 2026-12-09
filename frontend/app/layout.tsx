import type { Metadata } from "next";
import Link from "next/link";
import { Space_Grotesk, IBM_Plex_Mono } from "next/font/google";
import { NavLinks } from "@/components/NavLinks";
import "./globals.css";

const spaceGrotesk = Space_Grotesk({
  variable: "--font-sans",
  subsets: ["latin"],
});

const ibmPlexMono = IBM_Plex_Mono({
  variable: "--font-mono",
  weight: ["400", "500", "600"],
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "SYN | Espace de recherche",
  description: "Explorez les essais et la littérature biomédicale avec SYN.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="fr">
      <body
        className={`${spaceGrotesk.variable} ${ibmPlexMono.variable} antialiased`}
      >
        <div className="min-h-screen">
          <nav className="sticky top-0 z-40 border-b border-[var(--syn-border)] bg-white/95 backdrop-blur">
            <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-6">
              <Link href="/" className="inline-flex items-center gap-3 self-start text-[var(--syn-text)]">
                <span className="flex size-9 items-center justify-center rounded-xl bg-[var(--syn-accent)] text-sm font-bold tracking-tight text-white">S</span>
                <span className="flex flex-col leading-none">
                  <span className="text-lg font-bold tracking-tight">SYN</span>
                  <span className="mt-1 text-[10px] font-medium tracking-[0.12em] text-[var(--syn-muted)] uppercase">Espace de recherche</span>
                </span>
              </Link>
              <NavLinks />
            </div>
          </nav>
          <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 sm:py-10">{children}</div>
        </div>
      </body>
    </html>
  );
}
