import { CELL_ASPECT, COLS, GARMENTS, PALETTE, ROWS, glyphForTone } from "./garments";
import type { Garment, GarmentId } from "./garments";

export type Transition = "swirl" | "knit";
type Mode = Transition | "dissolve";
export type Phase = "hold" | "out" | "gap" | "in";

export interface Timings {
  hold: number;
  out: number;
  gap: number;
  in: number;
}

const TIMINGS: Record<Mode, Timings> = {
  swirl: { hold: 1500, out: 800, gap: 200, in: 950 },
  knit: { hold: 1500, out: 750, gap: 150, in: 1250 },
  dissolve: { hold: 2600, out: 500, gap: 100, in: 500 },
};

export const timingsFor = (transition: Transition): Timings => TIMINGS[transition];

const CENTER_COL = COLS / 2;
const CENTER_ROW = ROWS / 2;
const SPOOL_ROW = ROWS - 1;
const TURNS = 1.35 * Math.PI * 2;
const STAGGER = 0.38;

interface Particle {
  col: number;
  row: number;
  glyph: string;
  rgb: number;
  tone: number;
  zone: string;
  fixed: boolean;
  radius: number;
  angle: number;
  stagger: number;
  dice: number;
}

interface GarmentScene {
  garment: Garment;
  particles: Particle[];
  knitOrder: Particle[];
  tables: Record<string, number[]>;
}

export interface Scene {
  garments: GarmentScene[];
  timings: Timings;
  mode: Mode;
  shimmer: boolean;
  cycle: number;
}

export interface Frame {
  glyph: string[];
  rgb: Int32Array;
  strength: Float32Array;
}

export interface FrameInfo {
  garment: GarmentId;
  next: GarmentId;
  phase: Phase;
  progress: number;
}

const hexToRgb = (hex: string) => parseInt(hex.slice(1), 16);
const LIGHT = hexToRgb(PALETTE.light);
const MID = hexToRgb(PALETTE.mid);
const DARK = hexToRgb(PALETTE.dark);
const brighter = (rgb: number) => (rgb === DARK ? MID : LIGHT);

const TABLE_SIZE = 24;
function colorTable(colors: string[]): number[] {
  const rgb = colors.map(hexToRgb);
  return Array.from({ length: TABLE_SIZE }, (_, i) => rgb[Math.floor((i / TABLE_SIZE) * rgb.length)]);
}
const lookup = (table: number[], tone: number) =>
  table[Math.max(0, Math.min(TABLE_SIZE - 1, Math.round(tone * (TABLE_SIZE - 1))))];

const hash = (a: number, b: number) => {
  const v = Math.sin(a * 127.1 + b * 311.7) * 43758.5453;
  return v - Math.floor(v);
};

function buildGarmentScene(id: GarmentId): GarmentScene {
  const garment = GARMENTS[id];
  const tables: Record<string, number[]> = {};
  for (const [name, zone] of Object.entries(garment.zones)) tables[name] = colorTable(zone.colors);

  let maxRadius = 0;
  const particles: Particle[] = garment.cells.map((cell) => {
    const dx = (cell.col + 0.5 - CENTER_COL) * CELL_ASPECT;
    const dy = cell.row + 0.5 - CENTER_ROW;
    const radius = Math.hypot(dx, dy);
    maxRadius = Math.max(maxRadius, radius);
    return {
      col: cell.col,
      row: cell.row,
      glyph: cell.glyph,
      rgb: lookup(tables[cell.zone], cell.tone),
      tone: cell.tone,
      zone: cell.zone,
      fixed: cell.fixed,
      radius,
      angle: Math.atan2(dy, dx),
      stagger: 0,
      dice: hash(cell.col, cell.row),
    };
  });
  for (const p of particles) p.stagger = (p.radius / maxRadius) * STAGGER + (p.dice - 0.5) * 0.06;

  const rowDirection = (row: number) => (row % 2 === 0 ? 1 : -1);
  const knitOrder = [...particles].sort((a, b) =>
    a.row === b.row ? (a.col - b.col) * rowDirection(a.row) : b.row - a.row,
  );
  return { garment, particles, knitOrder, tables };
}

export function createScene(
  states: readonly GarmentId[] = ["jacket", "jeans", "dress"],
  transition: Transition = "swirl",
  reducedMotion = false,
): Scene {
  if (states.length === 0) throw new Error("AsciiClothingLoader needs at least one garment in `states`.");
  const mode: Mode = reducedMotion ? "dissolve" : transition;
  const timings = TIMINGS[mode];
  return {
    garments: states.map(buildGarmentScene),
    timings,
    mode,
    shimmer: !reducedMotion,
    cycle: timings.hold + timings.out + timings.gap + timings.in,
  };
}

export function createFrame(): Frame {
  const size = COLS * ROWS;
  return { glyph: new Array<string>(size).fill(""), rgb: new Int32Array(size), strength: new Float32Array(size) };
}

function put(frame: Frame, col: number, row: number, glyph: string, rgb: number, strength: number) {
  if (col < 0 || row < 0 || col >= COLS || row >= ROWS) return;
  const i = row * COLS + col;
  if (frame.glyph[i] && frame.strength[i] > strength) return;
  frame.glyph[i] = glyph;
  frame.rgb[i] = rgb;
  frame.strength[i] = strength;
}

const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const easeOutCubic = (t: number) => 1 - (1 - t) ** 3;
const clamp01 = (v: number) => Math.max(0, Math.min(1, v));

function strokeGlyph(angle: number): string {
  const a = ((angle % Math.PI) + Math.PI) % Math.PI;
  if (a < Math.PI / 8 || a >= (7 * Math.PI) / 8) return "-";
  if (a < (3 * Math.PI) / 8) return "\\";
  if (a < (5 * Math.PI) / 8) return "|";
  return "/";
}

function drawHold(frame: Frame, g: GarmentScene, u: number, shimmer: boolean) {
  const sweep = -10 + u * (COLS + ROWS + 20);
  for (const p of g.particles) {
    if (!shimmer) {
      put(frame, p.col, p.row, p.glyph, p.rgb, p.tone);
      continue;
    }
    const band = Math.exp(-(((p.col + p.row - sweep) / 4.5) ** 2));
    if (band < 0.02) {
      put(frame, p.col, p.row, p.glyph, p.rgb, p.tone);
    } else {
      const tone = Math.min(1, p.tone + band * 0.26);
      const glyph = p.fixed ? p.glyph : glyphForTone(g.garment.zones[p.zone].glyphs, tone);
      put(frame, p.col, p.row, glyph, lookup(g.tables[p.zone], tone), tone);
    }
  }
}

function drawSwirl(frame: Frame, g: GarmentScene, u: number, leaving: boolean) {
  for (const p of g.particles) {
    const local = clamp01((u - p.stagger) / (1 - STAGGER));
    if (leaving ? local <= 0 : local >= 1) {
      put(frame, p.col, p.row, p.glyph, p.rgb, p.tone);
      continue;
    }
    if (!leaving && local <= 0) continue;
    const pull = leaving ? easeInOut(local) : 1 - easeOutCubic(local);
    const radius = p.radius * (1 - pull);
    const angle = p.angle + (leaving ? TURNS * pull : -TURNS * pull);
    const col = Math.floor(CENTER_COL + (radius * Math.cos(angle)) / CELL_ASPECT);
    const row = Math.floor(CENTER_ROW + radius * Math.sin(angle));
    const glyph = pull < 0.04 ? p.glyph : radius < 1.2 ? "*" : strokeGlyph(angle + Math.PI / 2);
    const rgb = pull > 0.55 ? LIGHT : pull > 0.12 ? brighter(p.rgb) : p.rgb;
    put(frame, col, row, glyph, rgb, p.tone + pull);
  }
}

function drawYarn(frame: Frame, from: Particle, rgb: number) {
  const dc = CENTER_COL - from.col;
  const dr = SPOOL_ROW - from.row;
  const steps = Math.max(Math.abs(dc), Math.abs(dr));
  for (let s = 1; s < steps; s++) {
    const col = Math.round(from.col + (dc * s) / steps);
    const row = Math.round(from.row + (dr * s) / steps);
    put(frame, col, row, ".", rgb, 3);
  }
}

function drawSpool(frame: Frame, rgb: number, amount: number) {
  const glyph = amount < 0.33 ? "o" : amount < 0.66 ? "O" : "@";
  put(frame, CENTER_COL, SPOOL_ROW, glyph, rgb, 5);
  if (amount > 0.5) {
    put(frame, CENTER_COL - 1, SPOOL_ROW, "(", rgb, 5);
    put(frame, CENTER_COL + 1, SPOOL_ROW, ")", rgb, 5);
  }
}

function drawKnit(frame: Frame, g: GarmentScene, u: number, leaving: boolean) {
  const order = g.knitOrder;
  const eased = leaving ? u * u * (3 - 2 * u) : u;
  const shown = Math.floor(order.length * (leaving ? 1 - eased : eased));
  for (let i = 0; i < shown; i++) {
    const p = order[i];
    const rgb = shown - i < 24 ? brighter(p.rgb) : p.rgb;
    put(frame, p.col, p.row, p.glyph, rgb, p.tone);
  }
  const spool = leaving ? eased : 1 - eased;
  if (shown > 0 && shown < order.length) {
    const head = order[shown - 1];
    drawYarn(frame, head, MID);
    put(frame, head.col, head.row, "@", LIGHT, 6);
  }
  drawSpool(frame, LIGHT, spool);
}

function drawDissolve(frame: Frame, g: GarmentScene, u: number, leaving: boolean) {
  for (const p of g.particles) {
    if (leaving ? p.dice >= u : p.dice < u) put(frame, p.col, p.row, p.glyph, p.rgb, p.tone);
  }
}

function drawGap(frame: Frame, scene: Scene, u: number) {
  if (scene.mode === "knit") {
    drawSpool(frame, LIGHT, 1);
  } else if (scene.mode === "swirl") {
    const pulse = Math.sin(u * Math.PI);
    const col = CENTER_COL;
    const row = CENTER_ROW;
    put(frame, col, row, pulse > 0.4 ? "@" : "O", LIGHT, 9);
    if (pulse > 0.55) {
      put(frame, col - 1, row, "-", MID, 8);
      put(frame, col + 1, row, "-", MID, 8);
      put(frame, col, row - 1, "|", MID, 8);
      put(frame, col, row + 1, "|", MID, 8);
    }
  }
}

export function sample(scene: Scene, ms: number, frame: Frame): FrameInfo {
  frame.glyph.fill("");
  frame.rgb.fill(0);
  frame.strength.fill(0);

  const { hold, out, gap, in: inMs } = scene.timings;
  const count = scene.garments.length;
  const total = scene.cycle * count;
  const t = ((ms % total) + total) % total;
  const index = Math.floor(t / scene.cycle);
  const from = scene.garments[index];
  const to = scene.garments[(index + 1) % count];
  let local = t - index * scene.cycle;

  const info = (phase: Phase, progress: number): FrameInfo => ({
    garment: from.garment.id,
    next: to.garment.id,
    phase,
    progress,
  });

  if (local < hold) {
    const u = local / hold;
    drawHold(frame, from, u, scene.shimmer);
    return info("hold", u);
  }
  local -= hold;
  const drawTransition = scene.mode === "swirl" ? drawSwirl : scene.mode === "knit" ? drawKnit : drawDissolve;
  if (local < out) {
    const u = local / out;
    drawTransition(frame, from, u, true);
    return info("out", u);
  }
  local -= out;
  if (local < gap) {
    const u = local / gap;
    drawGap(frame, scene, u);
    return info("gap", u);
  }
  local -= gap;
  const u = local / inMs;
  drawTransition(frame, to, u, false);
  return info("in", u);
}
