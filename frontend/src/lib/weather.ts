import { Cloud, CloudDrizzle, CloudFog, CloudLightning, CloudRain, CloudSnow, CloudSun, Moon, Sun, type LucideIcon } from "lucide-react";

import type { Lang } from "./format";

// Kody pogody WMO używane przez Open-Meteo.
type Kind = "clear" | "partly" | "cloudy" | "fog" | "drizzle" | "rain" | "snow" | "storm";

export function weatherKind(code: number): Kind {
  if (code === 0) return "clear";
  if (code <= 2) return "partly";
  if (code === 3) return "cloudy";
  if (code === 45 || code === 48) return "fog";
  if (code >= 51 && code <= 57) return "drizzle";
  if ((code >= 61 && code <= 67) || (code >= 80 && code <= 82)) return "rain";
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return "snow";
  if (code >= 95) return "storm";
  return "cloudy";
}

const ICONS: Record<Kind, LucideIcon> = {
  clear: Sun,
  partly: CloudSun,
  cloudy: Cloud,
  fog: CloudFog,
  drizzle: CloudDrizzle,
  rain: CloudRain,
  snow: CloudSnow,
  storm: CloudLightning,
};

const LABELS: Record<Lang, Record<Kind, string>> = {
  pl: { clear: "Bezchmurnie", partly: "Częściowe zachmurzenie", cloudy: "Pochmurno", fog: "Mgła", drizzle: "Mżawka", rain: "Deszcz", snow: "Śnieg", storm: "Burza" },
  en: { clear: "Clear", partly: "Partly cloudy", cloudy: "Cloudy", fog: "Fog", drizzle: "Drizzle", rain: "Rain", snow: "Snow", storm: "Thunderstorm" },
};

export function weatherIcon(code: number, isDay = true): LucideIcon {
  const kind = weatherKind(code);
  return kind === "clear" && !isDay ? Moon : ICONS[kind];
}

export function weatherLabel(code: number, lang: Lang): string {
  return LABELS[lang][weatherKind(code)];
}
