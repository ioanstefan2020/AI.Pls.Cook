import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom";
import React from "react";
import { StateBanner } from "./StateBanner";
import { getTranslation, translateExplanation } from "./i18n";

describe("T-65 Polish: loading/empty states, RO/EN, mobile panel", () => {
  it("renders loading and empty StateBanner variants cleanly", () => {
    const { rerender } = render(
      <StateBanner variant="loading" title={getTranslation("ro", "loadingAsset")} />
    );
    expect(screen.getByTestId("state-banner-loading")).toBeInTheDocument();
    expect(screen.getByText("Se încarcă detaliile elementului...")).toBeInTheDocument();

    rerender(
      <StateBanner
        variant="empty"
        title="Inspecție element"
        description={getTranslation("en", "noElementSelected")}
      />
    );
    expect(screen.getByTestId("state-banner-empty")).toBeInTheDocument();
    expect(
      screen.getByText("Click an element on the map or list to view details.")
    ).toBeInTheDocument();
  });

  it("translates Round 2 imagery explanations between RO and EN", () => {
    expect(
      translateExplanation("detected in 4 images, best score 0.82", "ro")
    ).toBe("Detectat în 4 imagini, scor maxim 0.82");
    expect(
      translateExplanation("3 images show no pole within 12 m", "ro")
    ).toBe("3 imagini nu arată niciun stâlp pe o rază de 12 m");
    expect(
      translateExplanation("Detectat în 4 imagini, scor maxim 0.82", "en")
    ).toBe("detected in 4 images, best score 0.82");
  });
});
