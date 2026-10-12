import { useMemo } from "react";

import type { Day } from "../../lib/days";
import { useLang } from "../../lib/i18n";
import { useWeather } from "../../lib/queries";
import { weatherIcon, weatherLabel } from "../../lib/weather";

type Daily = { code: number; max: number; min: number; precipitation: number | null };
export type DailyWeather = Map<Day, Daily>;

/** Prognoza dzienna (14 dni) z karty pogody, po dacie. Bez lokalizacji albo internetu: pusta mapa. */
export function useDailyWeather(): DailyWeather {
  const weather = useWeather().data;
  return useMemo(() => new Map(weather?.available ? weather.daily.map((d) => [d.date, d] as const) : []), [weather]);
}

/** Mała ikona pogody z temperaturą maksymalną przy nagłówku dnia. */
export function DayWeather({ day, weather, compact = false }: { day: Day; weather: DailyWeather; compact?: boolean }) {
  const lang = useLang();
  const d = weather.get(day);
  if (!d) return null;
  const Icon = weatherIcon(d.code);
  const title = `${weatherLabel(d.code, lang)}, ${Math.round(d.min)}–${Math.round(d.max)}°C${d.precipitation != null ? `, ${lang === "pl" ? "opady" : "rain"} ${d.precipitation}%` : ""}`;
  return (
    <span className="inline-flex shrink-0 items-center gap-0.5 text-[10.5px] text-text-dim tabular-nums" title={title} aria-label={title} data-testid="day-weather">
      <Icon className="h-3.5 w-3.5 text-glow/90" />
      {!compact && `${Math.round(d.max)}°`}
    </span>
  );
}
