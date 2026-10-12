import { CalendarRange } from "lucide-react";
import { Link } from "react-router";

import { Card } from "../components/Card";
import { addDays } from "../lib/days";
import { dayKey } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import { useCalendars, useSchedule } from "../lib/shifts";
import { readableOn, shortHours } from "../pages/shifts/common";
import { ShiftStatus } from "../components/ShiftChip";

/** Najbliższe 14 dni z grafiku (Twoje zmiany; dni wolne puste). */
export function ShiftsCard({ now, tz }: { now: Date; tz: string }) {
  const t = useT();
  const lang = useLang();
  const today = dayKey(now, tz);
  const calendars = useCalendars();
  const mine = (calendars.data ?? []).filter((c) => c.owner === "me").map((c) => c.id);
  const schedule = useSchedule(today, addDays(today, 13), mine.length ? mine : undefined, calendars.isSuccess);
  const weekday = (day: string) => new Intl.DateTimeFormat(lang === "pl" ? "pl-PL" : "en-GB", { weekday: "narrow", timeZone: "UTC" }).format(new Date(`${day}T12:00:00Z`));

  const action = (
    <Link to="/grafik" className="text-[12px] text-text-dim transition hover:text-text">
      {t("shifts.open")} →
    </Link>
  );

  if (calendars.data && calendars.data.length === 0) {
    return (
      <Card title={t("shifts.title")} icon={CalendarRange} testId="card-shifts" actions={action}>
        <p className="text-[13px] text-text-dim">{t("shifts.empty")}</p>
        <Link to="/grafik" className="btn-primary mt-3 w-fit">
          {t("shifts.setup")}
        </Link>
      </Card>
    );
  }

  return (
    <Card title={t("shifts.title")} icon={CalendarRange} testId="card-shifts" actions={action}>
      <ShiftStatus className="mb-3 text-[13px]" tz={tz} now={now} />
      <div className="grid grid-cols-7 gap-1.5">
        {(schedule.data?.days ?? Array.from({ length: 14 }, (_, i) => ({ date: addDays(today, i), shifts: [], holidays: [], note: null }))).map((d) => {
          const shift = d.shifts.find((s) => s.kind !== "off");
          return (
            <div
              key={d.date}
              title={shift ? `${shift.name} ${shortHours(shift, tz, lang)}` : undefined}
              className={`flex flex-col items-center rounded-lg border py-1.5 text-[11px] ${d.date === today ? "border-glow/80" : "border-line"} ${d.holidays.length ? "text-warm" : "text-text-dim"}`}
            >
              <span>{weekday(d.date)}</span>
              <span className="text-[13px] text-text">{Number(d.date.slice(8))}</span>
              <span
                className="mt-0.5 flex h-5 min-w-6 items-center justify-center rounded-md px-1 text-[11px] font-bold"
                style={shift ? { background: shift.color, color: readableOn(shift.color) } : undefined}
              >
                {shift ? shift.code : ""}
              </span>
            </div>
          );
        })}
      </div>
    </Card>
  );
}
