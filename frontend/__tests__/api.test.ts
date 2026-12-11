import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";

const fetchMock = vi.fn();

beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockResolvedValue({ ok: true, json: async () => ({}) });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => vi.unstubAllGlobals());

describe("API client", () => {
  it("builds an encoded /api URL and omits empty query parameters", async () => {
    await api.searchTrials("lung cancer", "", undefined, 5);

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/trials/search?q=lung+cancer&limit=5",
      { cache: "no-store" },
    );
  });

  it("includes nonempty filters", async () => {
    await api.searchTrials("lung", "PHASE3", "RECRUITING");

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/trials/search?q=lung&phase=PHASE3&status=RECRUITING&limit=20",
      { cache: "no-store" },
    );
  });

  it("throws the status and path for a failed GET", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 404 });

    await expect(api.getTrial("NCT123")).rejects.toThrow("API error 404: /trials/NCT123");
  });

  it("throws the status and path for a failed POST", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 503 });

    await expect(api.triggerRun()).rejects.toThrow("API error 503: /agents/run");
  });

  it.each([
    [false, "/api/ingest/pdf"],
    [true, "/api/ingest/pdf/vision"],
  ])("routes vision=%s uploads to %s", async (vision, url) => {
    const file = new File(["pdf"], "paper.pdf", { type: "application/pdf" });

    await api.uploadPdf(file, vision);

    expect(fetchMock).toHaveBeenCalledWith(
      url,
      expect.objectContaining({ method: "POST", body: expect.any(FormData) }),
    );
    const form = fetchMock.mock.calls[0][1].body as FormData;
    expect(form.get("file")).toBe(file);
  });

  it("throws the upload error on a failed upload", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 413 });

    await expect(api.uploadPdf(new File(["pdf"], "paper.pdf"))).rejects.toThrow(
      "API error 413: upload",
    );
  });
});
