/**
 * Garment art, generated from geometry so it can be tuned without hand-editing
 * character grids. Pure math: safe to import during server rendering.
 *
 * Shapes are drawn in cell units on a COLS x ROWS grid. They are symmetric, so
 * most are described as a half outline using `mx`, the distance from the centre line.
 */

export const COLS = 48;
export const ROWS = 30;
/** Width of a character cell divided by its height. */
export const CELL_ASPECT = 0.6;

/** The only colours the loader draws with. Black is the surface behind them. */
export const PALETTE = {
  black: "#000000",
  light: "#d1d0d0",
  mid: "#988686",
  dark: "#5c4e4e",
} as const;
const { light: LIGHT, mid: MID, dark: DARK } = PALETTE;

export type GarmentId = "jacket" | "jeans" | "dress";

export interface Zone {
  /** Palette colours, spread evenly across the tone range from 0 to 1. */
  colors: string[];
  /** Sparse to dense. */
  glyphs: string;
}

export interface GarmentCell {
  col: number;
  row: number;
  glyph: string;
  zone: string;
  tone: number;
  /** Details such as seams and edges keep their glyph when light passes over them. */
  fixed: boolean;
}

export interface Garment {
  id: GarmentId;
  label: string;
  zones: Record<string, Zone>;
  cells: GarmentCell[];
}

type Point = readonly [number, number];
interface Paint {
  zone: string;
  tone: number;
  glyph?: string;
}

function inPoly(x: number, y: number, pts: readonly Point[]): boolean {
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, yi] = pts[i];
    const [xj, yj] = pts[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function distToSegment(x: number, y: number, a: Point, b: Point): number {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)));
  return Math.hypot(x - a[0] - t * dx, y - a[1] - t * dy);
}

const clamp01 = (v: number) => Math.max(0, Math.min(1, v));

export function glyphForTone(glyphs: string, tone: number): string {
  return glyphs[Math.min(glyphs.length - 1, Math.floor(clamp01(tone) * glyphs.length))];
}

/** Rasterise a paint function, then pick direction-aware glyphs for the outline. */
function rasterise(paint: (x: number, y: number, col: number, row: number) => Paint | null, zones: Record<string, Zone>) {
  const grid: (Paint | null)[] = [];
  for (let row = 0; row < ROWS; row++) {
    for (let col = 0; col < COLS; col++) grid.push(paint(col + 0.5, row + 0.5, col, row));
  }
  const empty = (col: number, row: number) =>
    col < 0 || row < 0 || col >= COLS || row >= ROWS || !grid[row * COLS + col];

  const cells: GarmentCell[] = [];
  for (let row = 0; row < ROWS; row++) {
    for (let col = 0; col < COLS; col++) {
      const p = grid[row * COLS + col];
      if (!p) continue;
      const left = empty(col - 1, row);
      const right = empty(col + 1, row);
      const up = empty(col, row - 1);
      const down = empty(col, row + 1);
      let glyph = p.glyph;
      let tone = clamp01(p.tone);
      if (!glyph && (left || right || up || down)) {
        tone = clamp01(tone + 0.24);
        if (up && left) glyph = "/";
        else if (up && right) glyph = "\\";
        else if (down && left) glyph = "\\";
        else if (down && right) glyph = "/";
        else if (down) glyph = "_";
        else if (up) glyph = "=";
        else glyph = "|";
      }
      cells.push({
        col,
        row,
        zone: p.zone,
        tone,
        fixed: Boolean(glyph),
        glyph: glyph ?? glyphForTone(zones[p.zone].glyphs, tone),
      });
    }
  }
  return cells;
}

// Jacket: a zip-front jacket with a pointed, folded-over collar and ribbed cuffs and hem.
const JACKET_TORSO: Point[] = [[0, 3.4], [4.4, 3.4], [10.8, 4.6], [11.6, 12], [11.4, 27.5], [0, 27.5]];
const JACKET_SLEEVE: Point[] = [[10.8, 4.6], [15.4, 5.6], [17.6, 12], [20.4, 25], [20.4, 27.5], [14.8, 27.5], [13.6, 18], [11.6, 12.6]];
const JACKET_NECK: Point[] = [[0, 2.9], [3.6, 2.9], [0, 6.2]];
const JACKET_COLLAR_LEAF: Point[] = [[3.6, 2], [7.6, 3], [8.8, 9.2], [4.2, 7.8], [0.7, 6.2]];

function buildJacket(): Garment {
  const zones: Record<string, Zone> = {
    body: { colors: [DARK, MID, MID, LIGHT], glyphs: "-=+*x#%@" },
    collar: { colors: [LIGHT], glyphs: "%" },
    rib: { colors: [DARK, MID, LIGHT], glyphs: "|" },
    seam: { colors: [DARK], glyphs: "|" },
    pocket: { colors: [LIGHT], glyphs: "/" },
    zip: { colors: [MID, LIGHT], glyphs: "=" },
    lining: { colors: [DARK], glyphs: ":" },
  };
  const cells = rasterise((x, y, col, row) => {
    const mx = Math.abs(x - 24);
    const side = x < 24 ? -1 : 1;
    const light = -0.04 * ((x - 24) / 24);
    // The back of the collar, seen through the open neck, then the neck itself.
    if (y >= 2 && y < 2.9 && mx < 3.8) return { zone: "collar", tone: 0.8 };
    if (inPoly(mx, y, JACKET_NECK)) return { zone: "lining", tone: 0.5, glyph: ":" };
    // The collar leaves, with a thin shadow where each one lies on the chest.
    if (inPoly(mx, y, JACKET_COLLAR_LEAF)) return { zone: "collar", tone: 0.8 };
    if (inPoly(mx - 0.7, y - 1, JACKET_COLLAR_LEAF)) return { zone: "lining", tone: 0.5, glyph: "." };
    const torso = inPoly(mx, y, JACKET_TORSO);
    const sleeve = inPoly(mx, y, JACKET_SLEEVE);
    if (!torso && !sleeve) return null;
    if (y > 25 && (torso || sleeve)) return { zone: "rib", tone: 0.45 + (col % 2) * 0.4, glyph: "|" };
    if (sleeve && !torso) {
      const across = Math.min(1, Math.abs(mx - (13.2 + (y - 6) * 0.26)) / 3.6);
      const fold = 0.05 * Math.sin(y * 1.1 + mx);
      return { zone: "body", tone: 0.5 - 0.24 * across * across + light + fold };
    }
    if (mx < 0.6) {
      if (row === 8) return { zone: "zip", tone: 1, glyph: "O" };
      return { zone: "zip", tone: 0.45 + (row % 2) * 0.5, glyph: row % 2 ? "=" : "-" };
    }
    if (distToSegment(mx, y, [4.8, 15.5], [7.8, 21]) < 0.62) {
      return { zone: "pocket", tone: 0.6, glyph: side < 0 ? "/" : "\\" };
    }
    if (distToSegment(mx, y, [11, 5], [11.6, 12.5]) < 0.55) return { zone: "seam", tone: 0.5, glyph: "|" };
    const volume = Math.cos((mx / 11.6) * (Math.PI / 2));
    const fold = 0.06 * Math.sin(x * 0.9 + y * 0.28);
    return { zone: "body", tone: 0.3 + 0.36 * volume + light + fold };
  }, zones);
  return { id: "jacket", label: "Jacket", zones, cells };
}

// Jeans: a diagonal weave with light contrast stitching. Worn areas lift to the mid tone.
const JEANS_OUTLINE: Point[] = [[0, 1.6], [11.6, 1.6], [12.8, 9], [12.2, 16], [11.2, 29], [2.2, 29], [0.9, 15], [0, 12.4]];

function buildJeans(): Garment {
  const zones: Record<string, Zone> = {
    denim: { colors: [DARK, DARK, DARK, MID, MID], glyphs: "::/+/x#%" },
    band: { colors: [DARK, MID], glyphs: "=" },
    stitch: { colors: [LIGHT], glyphs: "." },
    metal: { colors: [LIGHT], glyphs: "O" },
    shadow: { colors: [DARK], glyphs: "|" },
  };
  const cells = rasterise((x, y, col, row) => {
    const mx = Math.abs(x - 24);
    if (!inPoly(mx, y, JEANS_OUTLINE)) return null;
    const light = -0.1 * ((x - 24) / 24);

    if (y < 5) {
      if (row === 3 && mx < 1) return x < 24 ? { zone: "metal", tone: 1, glyph: "O" } : { zone: "band", tone: 0.5, glyph: "=" };
      if (Math.abs(mx - 8.5) < 0.6) return { zone: "stitch", tone: 0.6, glyph: "|" };
      if (row === 4) return { zone: "stitch", tone: 0.35, glyph: "_" };
      return { zone: "band", tone: 0.55 + light, glyph: "=" };
    }
    // Fly: stitched curve on one side, a dark centre seam down to the crotch.
    if (y < 12.4 && mx < 0.6) return { zone: "shadow", tone: 0.5, glyph: "|" };
    const flyEdge = y < 9.5 ? 2.5 : 2.5 * Math.sqrt(Math.max(0, 1 - ((y - 9.5) / 3) ** 2));
    if (x > 24 && y < 12.6 && Math.abs(x - 24 - flyEdge) < 0.55) return { zone: "stitch", tone: 0.55, glyph: ":" };
    // Rivet and front pocket curve.
    const pocket = Math.hypot((mx - 12) / 6.4, (y - 4.6) / 5.4);
    if (Math.abs(pocket - 1) < 0.075) return { zone: "stitch", tone: 0.7, glyph: mx > 9 ? "." : x < 24 ? "\\" : "/" };
    if (row === 5 && Math.abs(mx - 6) < 0.6) return { zone: "metal", tone: 0.8, glyph: "o" };
    // Double-stitched hem and a contrast inseam.
    if (row === 27) return { zone: "stitch", tone: 0.8, glyph: "-" };
    if (y > 28) return { zone: "denim", tone: 0.6, glyph: "_" };
    if (y > 15 && Math.abs(mx - (0.9 + (y - 15) * 0.09) - 0.9) < 0.5 && row % 2 === 0) {
      return { zone: "stitch", tone: 0.45, glyph: ":" };
    }

    // Worn denim: lighter on the thighs and knees, dark at the edges.
    const leg = mx - 6.6;
    const wear = Math.exp(-((leg / 3.2) ** 2)) * (0.3 * Math.exp(-(((y - 13) / 6) ** 2)) + 0.34 * Math.exp(-(((y - 21) / 4) ** 2)));
    const weave = (col + row) % 2 === 0 ? 0.05 : -0.05;
    return { zone: "denim", tone: 0.44 + wear + light + weave };
  }, zones);
  return { id: "jeans", label: "Jeans", zones, cells };
}

// Dress: a slim bias-cut column with thin straps, a V neck and one long ribbon of sheen.
const DRESS_TOP = 5.6;
const DRESS_HEM = 28.6;
/** Half width down the body: bust, waist, hip, then a long clean line to the hem. */
const DRESS_WIDTHS: Point[] = [[DRESS_TOP, 5.8], [8, 6.8], [13, 4.2], [18, 6.4], [DRESS_HEM, 9.8]];

function dressWidth(y: number): number {
  // Straight runs between points: on a character grid, an even slope reads as one clean line.
  for (let i = 1; i < DRESS_WIDTHS.length; i++) {
    const [y1, w1] = DRESS_WIDTHS[i];
    const [y0, w0] = DRESS_WIDTHS[i - 1];
    if (y <= y1) return w0 + ((w1 - w0) * (y - y0)) / (y1 - y0);
  }
  return DRESS_WIDTHS[DRESS_WIDTHS.length - 1][1];
}

function buildDress(): Garment {
  const zones: Record<string, Zone> = {
    cloth: { colors: [DARK, MID, MID, LIGHT], glyphs: "::;;!!||" },
    strap: { colors: [LIGHT], glyphs: "|" },
  };
  const cells = rasterise((x, y) => {
    const mx = Math.abs(x - 24);
    if (y < DRESS_TOP + 0.6 && distToSegment(mx, y, [3, 1.2], [4.6, 6.2]) < 0.55) {
      return { zone: "strap", tone: 0.9, glyph: x < 24 ? "/" : "\\" };
    }
    if (y < DRESS_TOP || y > DRESS_HEM) return null;
    const width = dressWidth(y);
    const neckline = DRESS_TOP + 3.4 * Math.max(0, 1 - mx / 3.6);
    if (mx > width || y < neckline) return null;
    // The sheen curves with the body as the cloth falls, which keeps it from reading as a stripe.
    const fall = (y - DRESS_TOP) / (DRESS_HEM - DRESS_TOP);
    const sheenAt = 24 + width * (-0.34 + 0.62 * Math.sin(fall * Math.PI * 1.15));
    const sheen = Math.exp(-(((x - sheenAt) / (1.3 + width * 0.16)) ** 2));
    const volume = Math.cos((mx / width) * (Math.PI / 2));
    return { zone: "cloth", tone: 0.1 + 0.4 * volume + 0.44 * sheen };
  }, zones);
  return { id: "dress", label: "Dress", zones, cells };
}

export const GARMENTS: Record<GarmentId, Garment> = {
  jacket: buildJacket(),
  jeans: buildJeans(),
  dress: buildDress(),
};
