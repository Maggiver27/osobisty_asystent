import { memo } from "react";

import type { Settings } from "../lib/types";

type Palette = { sky: [string, string, string, string]; sun: string; glow: number; ridges: [string, string, string, string]; water: string };

const PALETTES: Record<Exclude<Settings["ui.wallpaper"], "plain">, Palette> = {
  sunset: { sky: ["#040a17", "#0b1d3d", "#4a2a4a", "#f08a2c"], sun: "#ffb347", glow: 0.9, ridges: ["#1b2b4d", "#122140", "#0b1630", "#060d1d"], water: "#0b1730" },
  dawn: { sky: ["#07122a", "#1d3566", "#6b5a8e", "#f3a46b"], sun: "#ffd29a", glow: 0.7, ridges: ["#2a3d68", "#1b2d55", "#112042", "#081329"], water: "#0f1f3f" },
  night: { sky: ["#02060f", "#061026", "#0b1a3a", "#13284f"], sun: "#9ec9ff", glow: 0.25, ridges: ["#0f1c36", "#0b162c", "#081022", "#040a16"], water: "#060d1d" },
};

// Deterministyczny „losowy” ciąg, żeby drzewa nie skakały przy każdym renderze.
function seeded(seed: number) {
  let x = seed;
  return () => {
    x = (x * 16807) % 2147483647;
    return x / 2147483647;
  };
}

function ridge(points: number, base: number, height: number, seed: number): string {
  const rnd = seeded(seed);
  const step = 1600 / points;
  let d = `M0 900 L0 ${base}`;
  for (let i = 0; i <= points; i++) {
    const y = base - height * (0.35 + 0.65 * Math.abs(Math.sin(i * 0.9 + seed)) * rnd());
    d += ` L${(i * step).toFixed(0)} ${y.toFixed(0)}`;
  }
  return `${d} L1600 900 Z`;
}

function trees(count: number, baseY: number, seed: number): string {
  const rnd = seeded(seed);
  let d = "";
  for (let i = 0; i < count; i++) {
    const x = rnd() * 1600;
    const h = 18 + rnd() * 34;
    const w = h * 0.32;
    const y = baseY + rnd() * 26;
    d += `M${x.toFixed(0)} ${(y - h).toFixed(0)} L${(x - w).toFixed(0)} ${y.toFixed(0)} L${(x + w).toFixed(0)} ${y.toFixed(0)} Z `;
  }
  return d;
}

/** Krajobraz z mockupu narysowany w SVG (bez zewnętrznych zdjęć): niebo, słońce, pasma gór, las, jezioro.
 *  Zachód słońca jest u góry po prawej, bo tylko ten pas ekranu nie jest zasłonięty kartami. */
export const Wallpaper = memo(function Wallpaper({ variant }: { variant: Settings["ui.wallpaper"] }) {
  if (variant === "plain") return <div className="fixed inset-0 -z-10 bg-ink-900 print:hidden" />;
  const p = PALETTES[variant];
  return (
    <div className="fixed inset-0 -z-10 overflow-hidden bg-ink-900 print:hidden" aria-hidden>
      <svg className="h-full w-full" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor={p.sky[0]} />
            <stop offset="0.14" stopColor={p.sky[1]} />
            <stop offset="0.26" stopColor={p.sky[2]} />
            <stop offset="0.34" stopColor={p.sky[3]} />
            <stop offset="0.6" stopColor={p.sky[1]} />
          </linearGradient>
          <radialGradient id="sun" cx="1390" cy="230" r="620" gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor={p.sun} stopOpacity={p.glow} />
            <stop offset="0.12" stopColor={p.sun} stopOpacity={p.glow * 0.55} />
            <stop offset="0.45" stopColor={p.sun} stopOpacity={p.glow * 0.12} />
            <stop offset="1" stopColor={p.sun} stopOpacity="0" />
          </radialGradient>
          <radialGradient id="reflection" cx="1390" cy="560" r="260" gradientTransform="matrix(0.35 0 0 1 903.5 0)" gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor={p.sun} stopOpacity={p.glow * 0.35} />
            <stop offset="1" stopColor={p.sun} stopOpacity="0" />
          </radialGradient>
          <linearGradient id="fade" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stopColor="#050b18" stopOpacity="0.8" />
            <stop offset="0.5" stopColor="#050b18" stopOpacity="0.4" />
            <stop offset="1" stopColor="#050b18" stopOpacity="0" />
          </linearGradient>
        </defs>
        <rect width="1600" height="900" fill="url(#sky)" />
        <rect width="1600" height="900" fill="url(#sun)" />
        <circle cx="1390" cy="248" r="22" fill={p.sun} opacity={Math.min(1, p.glow + 0.1)} />
        <path d={ridge(9, 300, 170, 3)} fill={p.ridges[0]} opacity="0.92" />
        <path d={ridge(13, 360, 130, 7)} fill={p.ridges[1]} />
        <path d={trees(160, 390, 11)} fill={p.ridges[2]} />
        <path d={ridge(17, 430, 90, 13)} fill={p.ridges[2]} />
        <rect y="470" width="1600" height="430" fill={p.water} />
        <rect y="470" width="1600" height="300" fill="url(#reflection)" />
        <path d={trees(240, 640, 17)} fill={p.ridges[3]} />
        <rect y="690" width="1600" height="210" fill={p.ridges[3]} />
        <rect width="1600" height="900" fill="url(#fade)" />
      </svg>
    </div>
  );
});
