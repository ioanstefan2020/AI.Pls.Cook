import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, test, expect, vi } from "vitest";
import { SearchBar, pickResult } from "./SearchBar";

vi.mock("../api/client", () => ({
  searchAssets: vi.fn().mockResolvedValue({
    results: [
      {
        id: "E-0451",
        kind: "underground_cable",
        label: "LES 0.4kV PT 1234 -> CD 31",
        geom: {
          type: "LineString",
          coordinates: [
            [26.102, 44.432],
            [26.103, 44.433],
          ],
        },
      },
    ],
  }),
}));

describe("SearchBar (R-023, R-008)", () => {
  test("R-023: searches assets by ID/code and calls onSelectResult on click", async () => {
    const onSelect = vi.fn();
    render(<SearchBar onSelectResult={onSelect} placeholder="Căutare după ID..." />);

    const input = screen.getByPlaceholderText("Căutare după ID...");
    fireEvent.change(input, { target: { value: "E-0451" } });

    const option = await waitFor(() =>
      screen.getByText("LES 0.4kV PT 1234 -> CD 31")
    );
    expect(option).toBeDefined();

    fireEvent.click(option);
    expect(onSelect).toHaveBeenCalledWith(
      expect.objectContaining({
        id: "E-0451",
        kind: "underground_cable",
        label: "LES 0.4kV PT 1234 -> CD 31",
      })
    );
  });

  test("Enter is unambiguous: exact id or a single result, otherwise the list stays open", () => {
    const pole = (id: string) => ({ id, kind: "pole", label: id, geom: null as any });
    const ghosts = [pole("N-P-GHOST-01"), pole("N-P-GHOST-02")];
    expect(pickResult(ghosts, "GHOST")).toBeUndefined();
    expect(pickResult(ghosts, "n-p-ghost-02")?.id).toBe("N-P-GHOST-02");
    expect(pickResult([pole("N-P-0001")], "0001")?.id).toBe("N-P-0001");
    expect(pickResult([], "x")).toBeUndefined();
  });
});
