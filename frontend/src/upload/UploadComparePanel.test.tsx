import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import React from "react";
import { UploadComparePanel } from "./UploadComparePanel";
import { COMPARE_KINDS } from "./DiffLayer";

const jsonRes = (body: unknown) => ({
  ok: true,
  headers: { get: () => "application/json" },
  json: async () => body,
});

const datasets = {
  active: "ds-legacy-01",
  items: [
    { dataset_id: "ds-legacy-01", name: "Legacy GIS", role: "legacy", n_nodes: 269, n_edges: 276, uploaded_at: "", source_file: "a.geojson" },
    { dataset_id: "ds-ref-02", name: "Referință 2026", role: "reference", n_nodes: 300, n_edges: 290, uploaded_at: "", source_file: "b.kmz" },
  ],
};

const disc = (id: string, kind: string) => ({
  id,
  kind,
  asset_id: `A-${id}`,
  proposed_change: { type: "Feature", geometry: { type: "Point", coordinates: [26.065, 44.28] } },
  supporting: [],
  contradicting: [],
  confidence: 0.8,
  lane: "desk",
  status: "open",
  impact_clients: 0,
});

const discrepancies = {
  items: [
    disc("D1", "missing_in_gis"),
    disc("D2", "missing_in_gis"),
    disc("D3", "ghost_in_gis"),
    disc("D4", "moved"),
    disc("D5", "attribute_mismatch"),
    disc("D6", "connectivity_mismatch"),
  ],
  total: 6,
};

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/gis/datasets") return jsonRes(datasets);
    if (url === "/api/gis/upload")
      return jsonRes({ dataset_id: "ds-new", name: "nou.geojson", n_nodes: 120, n_edges: 98, warnings: ["3 fără tensiune"] });
    if (url.endsWith("/activate")) return jsonRes({ active: "ds-ref-02", rebuild_ms: 310, open_discrepancies: 23 });
    if (url.startsWith("/api/discrepancies")) return jsonRes(discrepancies);
    throw new Error(`unexpected ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function renderPanel(extra: Partial<React.ComponentProps<typeof UploadComparePanel>> = {}) {
  const props = {
    isOpen: true,
    onClose: vi.fn(),
    visibleKinds: COMPARE_KINDS,
    onToggleKind: vi.fn(),
    onDiscrepanciesChange: vi.fn(),
    onOpenReview: vi.fn(),
    ...extra,
  };
  render(<UploadComparePanel {...props} />);
  return props;
}

describe("UploadComparePanel", () => {
  it("R-p1-012 T-64: rejects a .txt file and a file over 50 MB", async () => {
    renderPanel();
    const input = screen.getByTestId("gis-file-input");
    fireEvent.change(input, { target: { files: [new File(["x"], "notes.txt", { type: "text/plain" })] } });
    expect(await screen.findByText(/Format neacceptat/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Încarcă" })).toBeDisabled();

    const big = new File(["x"], "mare.geojson");
    Object.defineProperty(big, "size", { value: 51 * 1024 * 1024 });
    fireEvent.change(input, { target: { files: [big] } });
    expect(await screen.findByText(/peste 50 MB/)).toBeInTheDocument();
  });

  it("R-p1-012 T-64: uploads a .geojson and shows node and edge counts", async () => {
    renderPanel();
    fireEvent.change(screen.getByTestId("gis-file-input"), {
      target: { files: [new File(["{}"], "nou.geojson", { type: "application/geo+json" })] },
    });
    fireEvent.click(screen.getByRole("button", { name: "Încarcă" }));
    expect(await screen.findByText("120 noduri · 98 tronsoane")).toBeInTheDocument();
    expect(screen.getByText("3 fără tensiune")).toBeInTheDocument();
    const call = fetchMock.mock.calls.find((c) => c[0] === "/api/gis/upload")!;
    const body = call[1].body as FormData;
    expect(body.get("role")).toBe("legacy");
    expect((body.get("file") as File).name).toBe("nou.geojson");
  });

  it("R-p1-012 T-64: lists datasets and activates one showing open discrepancies", async () => {
    const props = renderPanel();
    expect(await screen.findByText("Legacy GIS")).toBeInTheDocument();
    expect(screen.getByText("Referință 2026")).toBeInTheDocument();
    expect(screen.getByText("Activ")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Activează" }));
    expect(await screen.findByText(/23 discrepanțe deschise/)).toBeInTheDocument();
    expect(screen.getByText(/310 ms/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("/api/gis/datasets/ds-ref-02/activate", { method: "POST" });
    await waitFor(() => expect(props.onDiscrepanciesChange).toHaveBeenCalledTimes(2));
  });

  it("R-p1-012 T-64: shows counts per comparison kind and toggles chips", async () => {
    const props = renderPanel();
    expect(await screen.findByTestId("diff-count-missing_in_gis")).toHaveTextContent("2");
    expect(screen.getByTestId("diff-count-ghost_in_gis")).toHaveTextContent("1");
    expect(screen.getByTestId("diff-count-moved")).toHaveTextContent("1");
    expect(screen.getByTestId("diff-count-attribute_mismatch")).toHaveTextContent("1");
    await waitFor(() => expect(props.onDiscrepanciesChange).toHaveBeenCalled());
    const passed = (props.onDiscrepanciesChange as ReturnType<typeof vi.fn>).mock.calls[0][0];
    expect(passed.map((d: { id: string }) => d.id)).toEqual(["D1", "D2", "D3", "D4", "D5"]);
    fireEvent.click(screen.getByTestId("diff-chip-ghost_in_gis"));
    expect(props.onToggleKind).toHaveBeenCalledWith("ghost_in_gis");
  });

  it("R-p1-012 T-64: review button calls the callback with the visible kinds", async () => {
    const props = renderPanel({ visibleKinds: ["missing_in_gis", "moved"] });
    await screen.findByTestId("diff-count-moved");
    fireEvent.click(screen.getByRole("button", { name: "Vezi în coada de revizuire" }));
    expect(props.onOpenReview).toHaveBeenCalledWith(["missing_in_gis", "moved"]);
  });
});
