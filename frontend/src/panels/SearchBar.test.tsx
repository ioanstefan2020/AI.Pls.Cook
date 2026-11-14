import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, test, expect, vi } from "vitest";
import { SearchBar } from "./SearchBar";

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
});
