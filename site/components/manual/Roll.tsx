import { useEffect, useId, useRef, useState } from "react";

import { noteGrid } from "../../lib/questions.js";

// A hit's kind by its pattern's letter, and how far its square sits inside its step, in twelfths:
// an accent the largest, a soft hit the smallest, so size tells them apart beside colour.
const HITS: Record<string, readonly [kind: string, twelfths: number]> = {
  X: ["accent", 1],
  x: ["normal", 2],
  o: ["soft", 3],
};

/** A section's pattern, its most typical bar from `get_sections`, as a piano roll: a lane a drum,
 * a column a step, the beats' lines heavier, and a square a hit. Its colours are site.css's.
 * Where it is wider than its card it scrolls, and Tab stops on it, for the arrow keys. */
export function Roll({ lines }: { lines: string[] }) {
  const accent = useId();
  const box = useRef<HTMLDivElement>(null);
  const [scrolls, setScrolls] = useState(false);
  useEffect(() => {
    const roll = box.current!;
    const sizes = new ResizeObserver(() => setScrolls(roll.scrollWidth > roll.clientWidth));
    sizes.observe(roll);
    sizes.observe(roll.firstElementChild!);
    return () => sizes.disconnect();
  }, []);
  const { rows, perBeat }: { rows: { drum: string; cells: string[] }[]; perBeat: number } = noteGrid(lines);
  const steps = Math.max(1, ...rows.map(({ cells }) => cells.length));
  const size = Math.max(10, Math.min(20, Math.floor(480 / steps)));
  const names = 12 + 7 * Math.max(0, ...rows.map(({ drum }) => drum.length));
  const [width, height] = [names + steps * size, rows.length * size];
  return (
    <div
      ref={box}
      className="roll"
      role="img"
      aria-label={`Its most typical bar: ${lines.map((line) => line.trim()).join("; ")}`}
      tabIndex={scrolls ? 0 : undefined}
    >
      <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height} aria-hidden="true">
        <linearGradient id={accent} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#F28D35" />
          <stop offset="100%" stopColor="#E2587A" />
        </linearGradient>
        <rect className="names" x={0} y={0} width={names} height={height} />
        {rows.map(({ drum }, row) => [
          <rect
            key={`lane-${row}`}
            className={row % 2 ? "lane odd" : "lane"}
            x={names}
            y={row * size}
            width={steps * size}
            height={size}
          />,
          <text key={`drum-${row}`} className="drum" x={names - 6} y={row * size + size / 2}>
            {drum}
          </text>,
        ])}
        {Array.from({ length: steps + 1 }, (_, step) => {
          const x = names + step * size;
          return <line key={step} className={step % perBeat ? "step" : "beat"} x1={x} y1={0} x2={x} y2={height} />;
        })}
        {rows.map(({ cells }, row) =>
          cells.map((cell, step) => {
            const hit = HITS[cell];
            if (!hit) {
              return null;
            }
            const [kind, twelfths] = hit;
            const inset = Math.round((size * twelfths) / 12);
            const [x, y, side] = [names + step * size + inset, row * size + inset, size - 2 * inset];
            const square = { width: side, height: side, rx: 2 };
            return [
              <rect key={`shade-${row}-${step}`} {...square} className="shade" x={x + 2} y={y + 2} />,
              <rect
                key={`hit-${row}-${step}`}
                {...square}
                x={x}
                y={y}
                fill={kind === "accent" ? `url(#${accent})` : undefined}
                className={`hit ${kind}`}
              />,
            ];
          }),
        )}
      </svg>
    </div>
  );
}
