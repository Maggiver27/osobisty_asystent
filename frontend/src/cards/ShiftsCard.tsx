import { CalendarRange } from "lucide-react";

import { Card } from "../components/Card";
import { useLang, useT } from "../lib/i18n";

/** Etap 0: zapowiedź karty. W etapie 1 pokazuje prawdziwe zmiany z grafiku. */
export function ShiftsCard({ now, tz }: { now: Date; tz: string }) {
  const t = useT();
  const lang = useLang();
  const days = Array.from({ length: 14 }, (_, i) => new Date(now.getTime() + i * 86_400_000));
  const weekday = new Intl.DateTimeFormat(lang === "pl" ? "pl-PL" : "en-GB", { weekday: "narrow", timeZone: tz });
  const dayNum = new Intl.DateTimeFormat("en-GB", { day: "numeric", timeZone: tz });
  return (
    <Card title={t("shifts.title")} icon={CalendarRange} testId="card-shifts">
      <div className="grid grid-cols-7 gap-1.5">
        {days.map((d) => (
          <div key={d.toISOString()} className="flex flex-col items-center rounded-lg border border-dashed border-line py-1.5 text-[11px] text-text-dim">
            <span>{weekday.format(d)}</span>
            <span className="text-[13px] text-text">{dayNum.format(d)}</span>
            <span className="mt-0.5 h-1.5 w-5 rounded-full bg-line" />
          </div>
        ))}
      </div>
      <p className="mt-3 text-[12.5px] text-text-dim">{t("shifts.soon")}</p>
    </Card>
  );
}
