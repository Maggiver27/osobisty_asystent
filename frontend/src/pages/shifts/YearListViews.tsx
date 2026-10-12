import { ChevronLeft, ChevronRight, Printer, StickyNote } from "lucide-react";

import { Loading } from "../../components/States";
import { capitalize, dayKey } from "../../lib/format";
import { addDays, addMonths, dayLabel, monthEnd, monthGrid, monthStart, sameMonth, type Day } from "../../lib/days";
import { useLang, useT } from "../../lib/i18n";
import { useSchedule, type ScheduleDay, type ShiftCalendar } from "../../lib/shifts";
import { CodeBadge, hours, readableOn } from "./common";

const visible = (day?: ScheduleDay) => (day?.shifts ?? []).filter((s) => s.kind !== "off" || s.source === "override");

/** Rok na jednym ekranie: 12 małych miesięcy, kolor dnia = zmiana. Klik w miesiąc otwiera go w widoku miesiąca. */
export function YearView({ active, tz, month, setMonth, onOpenMonth }: { active: ShiftCalendar; tz: string; month: Day; setMonth: (m: Day) => void; onOpenMonth: (m: Day) => void }) {
  const t = useT();
  const lang = useLang();
  const year = month.slice(0, 4);
  const schedule = useSchedule(`${year}-01-01`, `${year}-12-31`, [active.id]);
  const today = dayKey(new Date(), tz);
  const byDay = new Map((schedule.data?.days ?? []).map((d) => [d.date, d]));
  const months = Array.from({ length: 12 }, (_, i) => `${year}-${String(i + 1).padStart(2, "0")}-01`);
  const weekdays = monthGrid(months[0]).slice(0, 7).map((d) => dayLabel(d, lang, { weekday: "narrow" }));

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <button type="button" className="icon-btn" onClick={() => setMonth(addMonths(`${year}-01-01`, -12))} aria-label={t("sh.prevYear")}>
          <ChevronLeft className="h-4 w-4" />
        </button>
        <h2 className="min-w-[90px] text-center font-display text-[20px] font-light tracking-wide">{year}</h2>
        <button type="button" className="icon-btn" onClick={() => setMonth(addMonths(`${year}-01-01`, 12))} aria-label={t("sh.nextYear")}>
          <ChevronRight className="h-4 w-4" />
        </button>
        <span className="ml-2 text-[12.5px] text-text-dim">{active.name}</span>
      </div>
      {!schedule.data && <Loading />}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4" data-testid="year-view">
        {months.map((m) => (
          <button key={m} type="button" onClick={() => onOpenMonth(m)} className="glass glass-hover p-3 text-left">
            <div className="mb-1.5 text-[13px] font-semibold">{capitalize(dayLabel(m, lang, { month: "long" }))}</div>
            <div className="grid grid-cols-7 gap-[3px] text-center text-[9.5px] text-text-mute">
              {weekdays.map((w, i) => (
                <span key={i}>{w}</span>
              ))}
              {monthGrid(m).map((d) => {
                const shift = visible(byDay.get(d))[0];
                const inMonth = sameMonth(d, m);
                return (
                  <span
                    key={d}
                    className={`flex h-[18px] items-center justify-center rounded-[4px] text-[9.5px] ${inMonth ? "" : "invisible"} ${d === today ? "ring-1 ring-glow" : ""}`}
                    style={shift && inMonth ? { background: shift.color, color: readableOn(shift.color) } : undefined}
                    title={shift ? `${d} ${shift.name}` : d}
                  >
                    {Number(d.slice(8))}
                  </span>
                );
              })}
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}

/** Lista dni miesiąca: czytelna na telefonie i do wydruku (PDF z okna drukowania przeglądarki). */
export function ListView({ calendars, tz, month, setMonth }: { calendars: ShiftCalendar[]; tz: string; month: Day; setMonth: (m: Day) => void }) {
  const t = useT();
  const lang = useLang();
  const schedule = useSchedule(monthStart(month), monthEnd(month));
  const names = new Map(calendars.map((c) => [c.id, c.name]));
  const today = dayKey(new Date(), tz);
  const title = capitalize(dayLabel(month, lang, { month: "long", year: "numeric" }));

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 print:hidden">
        <button type="button" className="icon-btn" onClick={() => setMonth(addMonths(month, -1))} aria-label={t("sh.prevMonth")}>
          <ChevronLeft className="h-4 w-4" />
        </button>
        <h2 className="min-w-[170px] text-center font-display text-[20px] font-light tracking-wide">{title}</h2>
        <button type="button" className="icon-btn" onClick={() => setMonth(addMonths(month, 1))} aria-label={t("sh.nextMonth")}>
          <ChevronRight className="h-4 w-4" />
        </button>
        <button type="button" className="btn-ghost ml-auto px-3 py-1.5 text-[12.5px]" onClick={() => window.print()}>
          <Printer className="h-4 w-4" /> {t("sh.print")}
        </button>
      </div>
      <h2 className="hidden text-[20px] font-semibold print:block">{title}</h2>
      {!schedule.data && <Loading />}
      <ol className="glass divide-y divide-line/60 px-3 print:px-0" data-testid="list-view">
        {schedule.data?.days.map((d) => {
          const shifts = visible(d);
          const weekend = [5, 6].includes((new Date(`${d.date}T12:00:00Z`).getUTCDay() + 6) % 7);
          return (
            <li key={d.date} className={`flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-[13px] ${d.date === today ? "bg-accent/10" : ""}`}>
              <span className={`w-24 shrink-0 tabular-nums ${weekend ? "text-text" : "text-text-dim"}`}>{dayLabel(d.date, lang, { weekday: "short", day: "numeric", month: "short" })}</span>
              <span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1">
                {shifts.length === 0 && <span className="text-text-mute">{t("sh.kind.off")}</span>}
                {shifts.map((s, i) => (
                  <span key={`${s.calendar_id}-${i}`} className="flex items-center gap-1.5">
                    <CodeBadge code={s.code} color={s.color} size="sm" />
                    {s.icon && <span aria-hidden>{s.icon}</span>}
                    <span>{s.name}</span>
                    {s.start && <span className="text-text-dim">{hours(s, tz, lang)}</span>}
                    {calendars.length > 1 && <span className="text-text-mute">· {names.get(s.calendar_id)}</span>}
                    {s.note && <span className="text-text-dim">· {s.note}</span>}
                  </span>
                ))}
                {d.holidays.map((h) => (
                  <span key={h.name_en} className="text-warm">
                    {lang === "pl" ? h.name_pl : h.name_en}
                  </span>
                ))}
                {d.note && (
                  <span className="flex items-center gap-1 text-text-dim">
                    <StickyNote className="h-3.5 w-3.5" /> {d.note.text}
                  </span>
                )}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

/** Dni, w które wszystkie wybrane grafiki są wolne (np. Ty i partner) w najbliższych 90 dniach. */
export function CommonOff({ calendars, tz }: { calendars: ShiftCalendar[]; tz: string }) {
  const t = useT();
  const lang = useLang();
  const today = dayKey(new Date(), tz);
  const schedule = useSchedule(today, addDays(today, 89), calendars.map((c) => c.id));
  if (!schedule.data) return <Loading />;
  const free = schedule.data.days.filter((d) => !d.shifts.some((s) => ["work", "on_call", "training"].includes(s.kind))).map((d) => d.date);
  const blocks: [Day, Day][] = [];
  for (const day of free) {
    const last = blocks.at(-1);
    if (last && addDays(last[1], 1) === day) last[1] = day;
    else blocks.push([day, day]);
  }
  const label = (d: Day) => dayLabel(d, lang, { weekday: "short", day: "numeric", month: "short" });
  if (!blocks.length) return <p className="text-[12.5px] text-text-dim">{t("sh.common.none")}</p>;
  return (
    <ul className="max-h-72 space-y-1 overflow-y-auto text-[13px]" data-testid="common-off">
      {blocks.map(([a, b]) => (
        <li key={a} className="flex justify-between gap-2 rounded-lg border border-line px-3 py-1.5">
          <span>{a === b ? label(a) : `${label(a)} – ${label(b)}`}</span>
          <span className="text-text-dim">{t("sh.common.days", { n: Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000) + 1 })}</span>
        </li>
      ))}
    </ul>
  );
}
