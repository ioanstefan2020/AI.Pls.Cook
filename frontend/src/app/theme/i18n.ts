export type Language = "ro" | "en";

export const TRANSLATIONS = {
  ro: {
    appTitle: "GridTrust",
    appSubtitle: "PPC GIS Sidecar",
    searchPlaceholder: "Căutare după ID, POD, PT, adresă...",
    streets: "Străzi (OSM)",
    satellite: "Satelit (Esri)",
    blank: "Neutru",
    dashboard: "Dashboard",
    reviewAI: "Revizuire AI",
    heatmap: "Heatmap Încredere",
    legend: "Legendă Simbologie",
    layers: "Straturi Active",
    loadingNetwork: "Se încarcă rețeaua GIS...",
    trustScore: "Scor Încredere GIS (Trust)",
    verifiedEvidence: "Dovezi independente",
    factorsExplanations: "Factori & Explicații",
    discrepanciesFound: "Discrepanțe Identificate",
    techSpecs: "Specificație Tehnică (TechSpec)",
    gisAttributes: "Atribute GIS Oficiale",
    traceToPt: "Traseu spre PT",
    streetView: "Street View",
    satelliteView: "Satelit Google",
    recordCheck: "Înregistrează Verificare în Imagini",
    checkConfirmed: "Verificare confirmată și adăugată la dosarul activului!",
    approve: "Aprobă Modificarea",
    reject: "Respinge",
    fieldCheck: "Trimite în Teren",
    reviewQueue: "Coadă Revizuire Discrepanțe",
    officialGis: "Stare GIS Oficială",
    proposedAi: "Propunere AI din Dovezi",
    close: "Închide",
  },
  en: {
    appTitle: "GridTrust",
    appSubtitle: "PPC GIS Sidecar",
    searchPlaceholder: "Search by ID, POD, transformer, address...",
    streets: "Streets (OSM)",
    satellite: "Satellite (Esri)",
    blank: "Blank",
    dashboard: "Dashboard",
    reviewAI: "AI Review",
    heatmap: "Trust Heatmap",
    legend: "Symbology Legend",
    layers: "Active Layers",
    loadingNetwork: "Loading GIS electrical network...",
    trustScore: "GIS Trust Score",
    verifiedEvidence: "Independent Evidence",
    factorsExplanations: "Trust Factors & Explanations",
    discrepanciesFound: "Identified Discrepancies",
    techSpecs: "Technical Specification (TechSpec)",
    gisAttributes: "Official GIS Attributes",
    traceToPt: "Trace to Substation/PT",
    streetView: "Street View",
    satelliteView: "Google Satellite",
    recordCheck: "Record Visual Imagery Verification",
    checkConfirmed: "Verification confirmed and recorded in asset audit trail!",
    approve: "Approve Proposed Change",
    reject: "Reject",
    fieldCheck: "Send to Field Check",
    reviewQueue: "Discrepancy Review Queue",
    officialGis: "Official GIS State",
    proposedAi: "AI Proposal from Evidence",
    close: "Close",
  },
};

export function getTranslation(lang: Language, key: keyof typeof TRANSLATIONS.ro): string {
  return TRANSLATIONS[lang][key] || TRANSLATIONS.ro[key] || "";
}

// Plain-language translation for explanation texts
export function translateExplanation(text: string, lang: Language): string {
  if (lang === "ro") {
    if (text.includes("Work order") && text.includes("moved")) {
      return text
        .replace("Work order", "Ordinul de lucru")
        .replace(
          /says the cable was moved.*/i,
          "arată că acest cablu a fost relocat în teren"
        );
    }
    if (text.includes("Topology mismatch")) {
      return text.replace(
        "Topology mismatch reported by meter",
        "Neconcordanță topologică semnalată de contorul inteligent"
      );
    }
    return text;
  }
  if (lang === "en") {
    if (text.includes("Ordinul de lucru") && text.includes("WO-2291")) {
      return "Work order WO-2291 says the cable was moved";
    }
  }
  return text;
}
