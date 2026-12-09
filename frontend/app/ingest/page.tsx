import { PdfUploader } from "@/components/PdfUploader";

export default function IngestPage() {
  return (
    <main className="space-y-6">
      <header className="space-y-2 border-b border-[var(--syn-border)] pb-7">
        <p className="syn-eyebrow">Sources</p>
        <h1 className="text-3xl font-semibold tracking-tight">Importer un PDF</h1>
        <p className="text-sm text-[var(--syn-muted)]">
          Chargez un document et choisissez l&apos;extraction de texte ou l&apos;analyse des figures.
        </p>
      </header>
      <PdfUploader />
    </main>
  );
}
