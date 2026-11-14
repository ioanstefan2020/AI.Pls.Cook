// Programmatic high-DPI canvas icon generator for MapLibre GL
export interface IconDefinition {
  width: number;
  height: number;
  data: ImageData;
}

function createCanvas(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d")!;
  ctx.clearRect(0, 0, width, height);
  return [canvas, ctx];
}

// 1. Substation: large purple square
export function createSubstationIcon(size = 32): ImageData {
  const [, ctx] = createCanvas(size, size);
  ctx.fillStyle = "#8b5cf6";
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 3;
  ctx.fillRect(4, 4, size - 8, size - 8);
  ctx.strokeRect(4, 4, size - 8, size - 8);

  // Inner HV mark
  ctx.fillStyle = "#ffffff";
  ctx.font = `bold ${Math.floor(size * 0.35)}px sans-serif`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("ÎT", size / 2, size / 2);

  return ctx.getImageData(0, 0, size, size);
}

// 2. Transformer post: square red outline
export function createTransformerPostIcon(size = 28): ImageData {
  const [, ctx] = createCanvas(size, size);
  ctx.fillStyle = "#ffffff";
  ctx.strokeStyle = "#ef4444";
  ctx.lineWidth = 3.5;
  ctx.fillRect(4, 4, size - 8, size - 8);
  ctx.strokeRect(4, 4, size - 8, size - 8);

  // Red center symbol (PT)
  ctx.fillStyle = "#ef4444";
  ctx.font = `bold ${Math.floor(size * 0.35)}px sans-serif`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("PT", size / 2, size / 2);

  return ctx.getImageData(0, 0, size, size);
}

// 3. Pole transformer: triangle on circle
export function createPoleTransformerIcon(size = 28): ImageData {
  const [, ctx] = createCanvas(size, size);
  // Base circle
  ctx.fillStyle = "#ffffff";
  ctx.strokeStyle = "#f59e0b";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.arc(size / 2, size / 2, size / 2 - 3, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Inscribed triangle
  ctx.fillStyle = "#ef4444";
  ctx.beginPath();
  ctx.moveTo(size / 2, 5);
  ctx.lineTo(size - 6, size - 6);
  ctx.lineTo(6, size - 6);
  ctx.closePath();
  ctx.fill();

  return ctx.getImageData(0, 0, size, size);
}

// 4. Pole icon (parameterized by material: concrete, wood, metal)
export function createPoleIcon(material: "concrete" | "wood" | "metal", size = 20): ImageData {
  const [, ctx] = createCanvas(size, size);
  let color = "#64748b"; // concrete grey
  if (material === "wood") color = "#854d0e"; // wood brown
  if (material === "metal") color = "#0f172a"; // metal dark

  ctx.fillStyle = color;
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(size / 2, size / 2, size / 2 - 2, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  return ctx.getImageData(0, 0, size, size);
}

// 5. Distribution Box (diamond)
export function createDistributionBoxIcon(size = 24, isBranch = false): ImageData {
  const [, ctx] = createCanvas(size, size);
  const color = isBranch ? "#06b6d4" : "#0ea5e9";
  const half = size / 2;

  ctx.fillStyle = color;
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 2;

  ctx.beginPath();
  ctx.moveTo(half, 2);
  ctx.lineTo(size - 2, half);
  ctx.lineTo(half, size - 2);
  ctx.lineTo(2, half);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  return ctx.getImageData(0, 0, size, size);
}

// 6. Switch: bar (open = hollow, closed = solid)
export function createSwitchIcon(isOpen = false, size = 24): ImageData {
  const [, ctx] = createCanvas(size, size);
  const half = size / 2;

  ctx.strokeStyle = isOpen ? "#ef4444" : "#22c55e";
  ctx.lineWidth = 3;

  if (isOpen) {
    // Hollow open switch line disconnected
    ctx.beginPath();
    ctx.moveTo(3, half);
    ctx.lineTo(half - 3, half);
    ctx.stroke();

    ctx.beginPath();
    ctx.moveTo(half - 2, half);
    ctx.lineTo(size - 4, 4);
    ctx.stroke();
  } else {
    // Solid closed switch bar
    ctx.beginPath();
    ctx.moveTo(3, half);
    ctx.lineTo(size - 3, half);
    ctx.stroke();

    ctx.fillStyle = "#22c55e";
    ctx.beginPath();
    ctx.arc(half, half, 4, 0, Math.PI * 2);
    ctx.fill();
  }

  return ctx.getImageData(0, 0, size, size);
}

// 7. Client Dot: consumer blue, prosumer green, producer orange
export function createClientIcon(type: "consumer" | "prosumer" | "producer", size = 22): ImageData {
  const [, ctx] = createCanvas(size, size);
  const half = size / 2;

  let color = "#3b82f6"; // consumer blue
  if (type === "prosumer") color = "#10b981"; // prosumer green
  if (type === "producer") color = "#f97316"; // producer orange

  ctx.fillStyle = color;
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(half, half, half - 2, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Add symbol inside for prosumer / producer
  if (type === "prosumer") {
    // Up/down double arrow symbol
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(half - 2, half + 3);
    ctx.lineTo(half - 2, half - 3);
    ctx.lineTo(half - 4, half - 1);
    ctx.stroke();

    ctx.beginPath();
    ctx.moveTo(half + 2, half - 3);
    ctx.lineTo(half + 2, half + 3);
    ctx.lineTo(half + 4, half + 1);
    ctx.stroke();
  } else if (type === "producer") {
    // Lightning / star
    ctx.fillStyle = "#ffffff";
    ctx.beginPath();
    ctx.moveTo(half, 4);
    ctx.lineTo(half - 2, half);
    ctx.lineTo(half + 1, half);
    ctx.lineTo(half - 1, size - 4);
    ctx.lineTo(half + 3, half - 1);
    ctx.lineTo(half, half - 1);
    ctx.closePath();
    ctx.fill();
  }

  return ctx.getImageData(0, 0, size, size);
}

// 8. Detected Asset (camera-triangulated pole / transformer / street light / distribution box)
export function createDetectedAssetIcon(
  kind: "pole" | "pole_transformer" | "street_light" | "distribution_box",
  size = 30
): ImageData {
  const [, ctx] = createCanvas(size, size);
  const half = size / 2;

  // Outer cyan/blue camera detection badge
  ctx.fillStyle = "#ffffff";
  ctx.strokeStyle = "#0071E3";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.arc(half, half, half - 4, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  if (kind === "pole_transformer") {
    // Red/amber transformer triangle inside
    ctx.fillStyle = "#ef4444";
    ctx.strokeStyle = "#f59e0b";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(half, 7);
    ctx.lineTo(size - 8, size - 8);
    ctx.lineTo(8, size - 8);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  } else if (kind === "street_light") {
    // Amber street light glow dot
    ctx.fillStyle = "#f59e0b";
    ctx.beginPath();
    ctx.arc(half, half, 5.5, 0, Math.PI * 2);
    ctx.fill();
  } else if (kind === "distribution_box") {
    // Sky-blue diamond inside
    ctx.fillStyle = "#0ea5e9";
    ctx.beginPath();
    ctx.moveTo(half, 8);
    ctx.lineTo(size - 8, half);
    ctx.lineTo(half, size - 8);
    ctx.lineTo(8, half);
    ctx.closePath();
    ctx.fill();
  } else {
    // Detected pole core
    ctx.fillStyle = "#0071E3";
    ctx.beginPath();
    ctx.arc(half, half, 5, 0, Math.PI * 2);
    ctx.fill();
  }

  // Top-right camera lens badge dot (#1D1D1F with white lens dot)
  const badgeX = size - 6;
  const badgeY = 6;
  ctx.fillStyle = "#1D1D1F";
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.arc(badgeX, badgeY, 4.5, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = "#06B6D4";
  ctx.beginPath();
  ctx.arc(badgeX, badgeY, 1.8, 0, Math.PI * 2);
  ctx.fill();

  return ctx.getImageData(0, 0, size, size);
}

export function registerAllMapIcons(map: { addImage: (id: string, img: ImageData) => void; hasImage: (id: string) => boolean }) {
  const icons: Record<string, ImageData> = {
    "gt-icon-substation": createSubstationIcon(),
    "gt-icon-transformer-post": createTransformerPostIcon(),
    "gt-icon-pole-transformer": createPoleTransformerIcon(),
    "gt-icon-pole-concrete": createPoleIcon("concrete"),
    "gt-icon-pole-wood": createPoleIcon("wood"),
    "gt-icon-pole-metal": createPoleIcon("metal"),
    "gt-icon-dist-box": createDistributionBoxIcon(24, false),
    "gt-icon-branch-box": createDistributionBoxIcon(20, true),
    "gt-icon-switch-closed": createSwitchIcon(false),
    "gt-icon-switch-open": createSwitchIcon(true),
    "gt-icon-client-consumer": createClientIcon("consumer"),
    "gt-icon-client-prosumer": createClientIcon("prosumer"),
    "gt-icon-client-producer": createClientIcon("producer"),
    "gt-icon-detected-pole": createDetectedAssetIcon("pole"),
    "gt-icon-detected-transformer": createDetectedAssetIcon("pole_transformer"),
    "gt-icon-detected-light": createDetectedAssetIcon("street_light"),
    "gt-icon-detected-box": createDetectedAssetIcon("distribution_box"),
  };

  for (const [id, data] of Object.entries(icons)) {
    if (!map.hasImage(id)) {
      map.addImage(id, data);
    }
  }
}
