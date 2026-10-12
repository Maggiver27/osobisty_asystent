import { Search } from "lucide-react";

import { useLang, useT } from "../lib/i18n";
import { formatLongDate, formatTime } from "../lib/format";
import { useWeather } from "../lib/queries";
import { useNow } from "../lib/useNow";
import { weatherIcon, weatherLabel } from "../lib/weather";
import { PALETTE_EVENT } from "./CommandPalette";
import { Logo } from "./Logo";
import { ShiftChip } from "./ShiftChip";
import { StatusPills } from "./StatusPills";

export function TopBar({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const now = useNow();
  const weather = useWeather().data;
  const WeatherIcon = weather?.available ? weatherIcon(weather.current.code, weather.current.is_day) : null;

  return (
    <header className="flex items-center gap-4 px-4 pt-3 pb-2 md:gap-6 md:px-6 print:hidden">
      <Logo />
      <div className="hidden h-9 w-px bg-line md:block" />
      <div className="flex items-baseline gap-4">
        <span className="font-display text-[30px] font-light tracking-wide tabular-nums md:text-[34px]" data-testid="clock">
          {formatTime(now, tz, lang)}
        </span>
        <span className="hidden text-[15px] text-text lg:inline">{formatLongDate(now, tz, lang)}</span>
      </div>
      <div className="hidden items-center gap-2.5 sm:flex" title={weather?.available ? weatherLabel(weather.current.code, lang) : t("weather.unavailable")}>
        {weather?.available && WeatherIcon ? (
          <>
            <WeatherIcon className="h-8 w-8 text-warm" strokeWidth={1.6} />
            <div className="leading-tight">
              <div className="text-[15px] font-semibold">{Math.round(weather.current.temperature)}°C</div>
              <div className="text-[12.5px] text-text-dim">{weather.location}</div>
            </div>
          </>
        ) : (
          <span className="text-[12.5px] text-text-mute">{t("weather.unavailable")}</span>
        )}
      </div>
      <div className="ml-auto flex items-center gap-3">
        <button type="button" className="icon-btn" aria-label={t("palette.title")} title={`${t("palette.title")} (Ctrl+K)`} onClick={() => window.dispatchEvent(new Event(PALETTE_EVENT))}>
          <Search className="h-4 w-4" />
        </button>
        <ShiftChip tz={tz} now={now} />
        <StatusPills />
      </div>
    </header>
  );
}
