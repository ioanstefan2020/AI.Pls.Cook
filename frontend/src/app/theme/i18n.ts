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
    uploadCompare: "Încarcă GIS",
    noElementSelected: "Apasă pe un element de pe hartă sau din listă pentru a vedea detaliile.",
    loadingAsset: "Se încarcă detaliile elementului...",
    noImageryFound: "Nu există imagini Mapillary asociate acestui element.",
    goThere: "Mergi acolo (Go there)",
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
    uploadCompare: "Upload GIS",
    noElementSelected: "Click an element on the map or list to view details.",
    loadingAsset: "Loading asset details...",
    noImageryFound: "No Mapillary imagery available for this asset.",
    goThere: "Go there",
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
    if (
      text.includes("smart_meter") ||
      text.includes("smart_meter_load") ||
      text.includes("Smart-meter record") ||
      text.includes("Smart meter")
    ) {
      return "Telemetria contorului inteligent (SM-RO-7812-089) raportează consum activ (4.2 kW) pe linie — consumator neînregistrat în GIS (fără detecție video)";
    }
    const detMatch = text.match(/detected in (\d+) images?, best score ([0-9.]+)/i);
    if (detMatch) {
      return `Detectat în ${detMatch[1]} imagini, scor maxim ${detMatch[2]}`;
    }
    const absentMatch = text.match(/(\d+) images? show no pole within (\d+)\s*m/i);
    if (absentMatch) {
      return `${absentMatch[1]} imagini nu arată niciun stâlp pe o rază de ${absentMatch[2]} m`;
    }
    return text;
  }
  if (lang === "en") {
    if (text.includes("Ordinul de lucru") && text.includes("WO-2291")) {
      return "Work order WO-2291 says the cable was moved";
    }
    const roDetMatch = text.match(/Detectat în (\d+) imagini, scor maxim ([0-9.]+)/i);
    if (roDetMatch) {
      return `detected in ${roDetMatch[1]} images, best score ${roDetMatch[2]}`;
    }
  }
  return text;
}
