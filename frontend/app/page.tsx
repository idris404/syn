"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { AgentRunCard } from "@/components/AgentRunCard";
import { AlertBanner } from "@/components/AlertBanner";
import { KpiCard } from "@/components/KpiCard";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Toaster } from "@/components/ui/toaster";
import { useToastStore } from "@/components/ui/use-toast";
import { useWebSocket } from "@/hooks/useWebSocket";
import { api } from "@/lib/api";
import { AgentRun, KpiData, TrialSearchResult, WsMessage } from "@/lib/types";

export default function HomePage() {
  const [kpis, setKpis] = useState<KpiData | null>(null);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [recentTrials, setRecentTrials] = useState<TrialSearchResult[]>([]);
  const [alert, setAlert] = useState<WsMessage | null>(null);
  const { items, toast } = useToastStore();

  useEffect(() => {
    api.getKpis().then(setKpis).catch(() => null);
    api.getRuns().then((res) => setRuns(res.runs || [])).catch(() => null);
    api.searchTrials("cancer", undefined, undefined, 5)
      .then((res) => setRecentTrials(res.results || []))
      .catch(() => null);
  }, []);

  useWebSocket((msg) => {
    if (msg.type === "run_complete") {
      setAlert(msg);
      toast({ title: "Run terminé", description: msg.title || "Nouveau rapport prêt" });
      api.getRuns().then((res) => setRuns(res.runs || [])).catch(() => null);
      api.getKpis().then(setKpis).catch(() => null);
    }
  });

  const lastRun = useMemo(() => runs[0], [runs]);

  async function triggerRun() {
    try {
      const res = await api.triggerRun();
      toast({ title: "Run lancé", description: `Run ID: ${res.run_id}` });
      api.getRuns().then((r) => setRuns(r.runs || [])).catch(() => null);
    } catch (e) {
      toast({ title: "Erreur", description: e instanceof Error ? e.message : "Impossible de lancer le run" });
    }
  }

  return (
    <main className="space-y-8">
      <Toaster items={items} />
      <AlertBanner message={alert} onClose={() => setAlert(null)} />

      <header className="flex flex-col gap-2 border-b border-[var(--syn-border)] pb-7">
        <p className="syn-eyebrow">Vue d&apos;ensemble</p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Explorer les données de recherche</h1>
        <p className="max-w-2xl text-sm leading-6 text-[var(--syn-muted)]">
          Retrouvez vos essais, publications et rapports dans un espace de travail clair.
        </p>
      </header>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-label="Indicateurs">
        <KpiCard label="Essais suivis" value={kpis?.total_trials ?? "-"} />
        <KpiCard label="En recrutement" value={kpis?.recruiting_trials ?? "-"} />
        <KpiCard label="Articles enregistrés" value={kpis?.total_papers ?? "-"} />
        <KpiCard label="Rapports" value={kpis?.total_reports ?? "-"} />
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-3">
          <div>
            <p className="syn-eyebrow">Activité</p>
            <h2 className="mt-1 text-xl font-semibold">Dernier rapport</h2>
          </div>
          {lastRun ? (
            <AgentRunCard run={lastRun} />
          ) : (
            <Card className="min-h-40">
              <CardContent className="pt-6 text-sm text-[var(--syn-muted)]">
                Aucun rapport pour le moment.
              </CardContent>
            </Card>
          )}
        </div>
        <div className="space-y-3">
          <div>
            <p className="syn-eyebrow">Actions</p>
            <h2 className="mt-1 text-xl font-semibold">Continuer votre travail</h2>
          </div>
          <Card className="min-h-40">
            <CardHeader className="pb-2">
              <CardTitle>Créer un nouveau rapport</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap items-center gap-4">
              <Button onClick={triggerRun}>Lancer un run</Button>
              <Link href="/ingest" className="text-sm font-medium text-[var(--syn-accent)] hover:underline">
                Importer un PDF →
              </Link>
            </CardContent>
          </Card>
        </div>
      </section>

      <section className="space-y-3">
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className="syn-eyebrow">À parcourir</p>
            <h2 className="mt-1 text-xl font-semibold">Essais récents</h2>
          </div>
          <Link href="/trials" className="text-sm font-medium text-[var(--syn-accent)] hover:underline">
            Voir tous les essais →
          </Link>
        </div>
        <Card>
          <CardContent className="overflow-x-auto pt-2">
            <Table className="min-w-[700px]">
              <TableHeader>
                <TableRow>
                  <TableHead>NCT ID</TableHead>
                  <TableHead>Titre</TableHead>
                  <TableHead>Statut</TableHead>
                  <TableHead>Phase</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recentTrials.map((trial) => (
                  <TableRow key={trial.nct_id}>
                    <TableCell>
                      <Link href={`/trials/${trial.nct_id}`} className="font-medium text-[var(--syn-accent)] hover:underline">
                        {trial.nct_id}
                      </Link>
                    </TableCell>
                    <TableCell className="max-w-[440px] font-medium">{trial.title || "-"}</TableCell>
                    <TableCell>{trial.status || "-"}</TableCell>
                    <TableCell>{trial.phase || "-"}</TableCell>
                  </TableRow>
                ))}
                {!recentTrials.length ? (
                  <TableRow>
                    <TableCell colSpan={4} className="py-10 text-center text-[var(--syn-muted)]">
                      Aucun essai à afficher pour le moment.
                    </TableCell>
                  </TableRow>
                ) : null}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </section>
    </main>
  );
}
