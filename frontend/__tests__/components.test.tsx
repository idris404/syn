import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { FigureGallery } from "@/components/FigureGallery";
import { KpiCard } from "@/components/KpiCard";
import { ReportViewer } from "@/components/ReportViewer";
import { TrialCard } from "@/components/TrialCard";
import type { AgentRun, Figure, TrialSearchResult } from "@/lib/types";

afterEach(cleanup);

describe("core cards and viewers", () => {
  it("renders a KPI label, value, and hint", () => {
    render(<KpiCard label="Trials indexed" value={42} hint="Public records" />);

    expect(screen.getByText("Trials indexed")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(screen.getByText("Public records")).toBeInTheDocument();
  });

  it("renders trial metadata, status, and detail link", () => {
    const trial: TrialSearchResult = {
      id: "1",
      nct_id: "NCT123",
      title: "Example trial",
      status: "RECRUITING",
      phase: "PHASE3",
      sponsor: "Example sponsor",
      conditions: null,
      enrollment: null,
      start_date: null,
      completion_date: null,
      semantic_score: 0.875,
    };

    render(<TrialCard trial={trial} />);

    expect(screen.getByRole("link", { name: /Example trial/ })).toHaveAttribute(
      "href",
      "/trials/NCT123",
    );
    expect(screen.getByText("RECRUITING")).toHaveClass("status-recruiting");
    expect(screen.getByText("PHASE3")).toBeInTheDocument();
    expect(screen.getByText("Example sponsor")).toBeInTheDocument();
    expect(screen.getByText("Score: 0.875")).toBeInTheDocument();
  });

  it("renders report title, summary, finding, and Markdown body", () => {
    const run: AgentRun = {
      run_id: "run-1",
      status: "done",
      report_title: "Weekly report",
      report_summary: "Short summary",
      report_body: "## Evidence section\n\nSupported text.",
      key_findings: [
        { finding: "Key finding", evidence: "Source evidence", importance: "high" },
      ],
    };

    render(<ReportViewer run={run} />);

    expect(screen.getByRole("heading", { name: "Weekly report" })).toBeInTheDocument();
    expect(screen.getByText("Short summary")).toBeInTheDocument();
    expect(screen.getByText("Key finding")).toBeInTheDocument();
    expect(screen.getByText("Source evidence")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Evidence section" })).toBeInTheDocument();
    expect(screen.getByText("Supported text.")).toBeInTheDocument();
  });

  it("renders the figure gallery empty state", () => {
    render(<FigureGallery figures={[]} />);

    expect(screen.getByText("Aucune figure extraite pour ce contenu.")).toBeInTheDocument();
  });

  it("renders a figure interpretation without fetching data", () => {
    const figure: Figure = {
      id: "figure-1",
      upload_id: "upload-1",
      page_number: 1,
      figure_type: "kaplan_meier",
      raw_interpretation: "Survival curves separate",
      structured_data: { hazard_ratio: 0.72, p_value: 0.03 },
      confidence_score: 0.8,
    };

    render(<FigureGallery figures={[figure]} />);

    expect(screen.getByText("kaplan meier")).toBeInTheDocument();
    expect(screen.getByText("Confiance: 80%")).toBeInTheDocument();
    expect(screen.getByText("Survival curves separate...")).toBeInTheDocument();
    expect(screen.getByText("HR = 0.72 | p = 0.03")).toBeInTheDocument();
  });
});
