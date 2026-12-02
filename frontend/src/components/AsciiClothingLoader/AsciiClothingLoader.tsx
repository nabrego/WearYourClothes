import { useEffect, useMemo, useRef, useSyncExternalStore } from "react";
import type { CSSProperties } from "react";
import { createFrame, createScene, sample } from "./engine";
import type { Frame, Transition } from "./engine";
import { CELL_ASPECT, COLS, PALETTE, ROWS } from "./garments";
import type { GarmentId } from "./garments";

export interface AsciiClothingLoaderProps {
  size?: number;
  transition?: Transition;
  states?: readonly GarmentId[];
  speed?: number;
  paused?: boolean;
  time?: number;
  background?: string;
  label?: string;
  className?: string;
  style?: CSSProperties;
}

const FRAME_MS = 1000 / 30;
const FONT_STACK = 'ui-monospace, "SF Mono", Menlo, Consolas, "DejaVu Sans Mono", monospace';
const DEFAULT_STATES: readonly GarmentId[] = ["jacket", "jeans", "dress"];
const REDUCED_MOTION = "(prefers-reduced-motion: reduce)";

function subscribeToReducedMotion(onChange: () => void): () => void {
  if (typeof window.matchMedia !== "function") return () => {};
  const query = window.matchMedia(REDUCED_MOTION);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

const prefersReducedMotion = () =>
  typeof window.matchMedia === "function" && window.matchMedia(REDUCED_MOTION).matches;

const useReducedMotion = () => useSyncExternalStore(subscribeToReducedMotion, prefersReducedMotion, () => false);

const colorCache = new Map<number, string>();
function cssColor(rgb: number): string {
  let css = colorCache.get(rgb);
  if (!css) {
    css = `#${rgb.toString(16).padStart(6, "0")}`;
    colorCache.set(rgb, css);
  }
  return css;
}

function paint(ctx: CanvasRenderingContext2D, frame: Frame, cellWidth: number, cellHeight: number) {
  ctx.clearRect(0, 0, COLS * cellWidth, ROWS * cellHeight);
  for (let row = 0; row < ROWS; row++) {
    for (let col = 0; col < COLS; col++) {
      const i = row * COLS + col;
      const glyph = frame.glyph[i];
      if (!glyph) continue;
      ctx.fillStyle = cssColor(frame.rgb[i]);
      ctx.fillText(glyph, (col + 0.5) * cellWidth, (row + 0.5) * cellHeight);
    }
  }
}

export function AsciiClothingLoader({
  size = 240,
  transition = "swirl",
  states = DEFAULT_STATES,
  speed = 1,
  paused = false,
  time,
  background = PALETTE.black,
  label = "Loading",
  className,
  style,
}: AsciiClothingLoaderProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const reducedMotion = useReducedMotion();
  const statesKey = states.join(",");
  const scene = useMemo(
    () => createScene(statesKey.split(",") as GarmentId[], transition, reducedMotion),
    [statesKey, transition, reducedMotion],
  );

  const cellWidth = size / COLS;
  const cellHeight = cellWidth / CELL_ASPECT;
  const height = cellHeight * ROWS;

  const clock = useRef(0);
  const speedRef = useRef(speed);

  useEffect(() => {
    speedRef.current = speed;
  }, [speed]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 3);
    canvas.width = Math.round(size * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.font = `600 ${cellHeight * 0.96}px ${FONT_STACK}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    const frame = createFrame();
    const draw = (ms: number) => {
      sample(scene, ms, frame);
      paint(ctx, frame, cellWidth, cellHeight);
    };

    if (time !== undefined) {
      draw(time);
      return;
    }
    draw(clock.current);
    if (paused) return;

    let raf = 0;
    let last = 0;
    let visible = true;

    const tick = (now: number) => {
      raf = requestAnimationFrame(tick);
      if (!last) last = now;
      const elapsed = now - last;
      if (elapsed < FRAME_MS - 1) return;
      clock.current += Math.min(elapsed, 100) * speedRef.current;
      last = now;
      draw(clock.current);
    };
    const start = () => {
      last = 0;
      raf = requestAnimationFrame(tick);
    };

    const observer =
      typeof IntersectionObserver === "function"
        ? new IntersectionObserver(([entry]) => {
            if (entry.isIntersecting === visible) return;
            visible = entry.isIntersecting;
            cancelAnimationFrame(raf);
            if (visible) start();
          })
        : null;
    observer?.observe(canvas);
    start();

    return () => {
      cancelAnimationFrame(raf);
      observer?.disconnect();
    };
  }, [scene, size, height, cellWidth, cellHeight, paused, time]);

  return (
    <div
      role="status"
      aria-label={label}
      className={className}
      style={{ display: "inline-block", width: size, maxWidth: "100%", lineHeight: 0, background, ...style }}
    >
      <canvas ref={canvasRef} aria-hidden="true" style={{ display: "block", width: "100%", height: "auto" }} />
    </div>
  );
}
