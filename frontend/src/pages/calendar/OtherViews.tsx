import { CloudRain, Lock, Repeat, TriangleAlert } from "lucide-react";
import { useState, type DragEvent } from "react";

import { Loading } from "../../components/States";
import { formatTime } from "../../lib/format";
import { occurrenceKey, toLocal, zoned, type CalendarTask, type Occurrence, type ViewData } from "../../lib/calendar";
import { addDays, dayLabel, diffDays, monthGrid, sameMonth, type Day } from "../../lib/days";
import { useLang, useT } from "../../lib/i18n";
import { readableOn } from "../shifts/common";
import { DayWeather, type DailyWeather } from "./DayWeather";
import { coversDay, isoWeek } from "./util";

function occursOn(o: Occurrence, day: Day, tz: string): boolean {
  if (o.all_day) return coversDay(o, day);
  const s = zoned(o.start, tz);
  const e = zoned(o.end, tz);
  return s.day <= day && (e.day > day || (e.day === day && (e.minutes > 0 || s.day === day)));
}

function Chip({ occ, tz, onOpen, draggable, conflict, rain }: { occ: Occurrence; tz: string; onOpen: () => void; draggable?: boolean; conflict?: boolean; rain?: boolean }) {
  const t = useT();
  const lang = useLang();
  return (
    <button
      type="button"
      draggable={draggable}
      onDragStart={(e: DragEvent) => e.dataTransfer.setData("text/occurrence", occurrenceKey(occ))}
      onClick={(e) => {
        e.stopPropagation();
        onOpen();
      }}
      data-testid="event-chip"
      className={`flex w-full items-center gap-1 truncate rounded px-1 py-[1px] text-left text-[11px] leading-tight ${occ.status === "tentative" ? "border border-dashed border-current" : ""}`}
      style={occ.all_day ? { background: occ.color, color: readableOn(occ.color) } : { color: "var(--color-text)" }}
      title={occ.summary}
    >
      {!occ.all_day && <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: occ.color }} />}
      {!occ.all_day && <span className="shrink-0 text-text-dim tabular-nums">{formatTime(occ.start, tz, lang)}</span>}
      {occ.privacy === "private" && <Lock className="h-2.5 w-2.5 shrink-0" />}
      {occ.recurring && <Repeat className="h-2.5 w-2.5 shrink-0 opacity-70" />}
      {conflict && <TriangleAlert className="h-2.5 w-2.5 shrink-0 text-warm" />}
      {rain && <CloudRain className="h-2.5 w-2.5 shrink-0 text-glow" aria-label={t("cal.rain")} />}
      <span className="truncate">{occ.summary}</span>
    </button>
  );
}

type MonthProps = {
  month: Day;
  days: Day[];
  data?: ViewData;
  tz: string;
  today: Day;
  weekNumbers: boolean;
  weather: DailyWeather;
  onOpen: (occ: Occurrence) => void;
  onCreateDay: (day: Day) => void;
  onDayClick: (day: Day) => void;
  onMoveDays: (occ: Occurrence, days: number) => void;
  onDropTask?: (task: CalendarTask, day: Day) => void;
};

export function MonthCalendar({ month, days, data, tz, today, weekNumbers, weather, onOpen, onCreateDay, onDayClick, onMoveDays, onDropTask }: MonthProps) {
  const lang = useLang();
  const t = useT();
  const [over, setOver] = useState<Day | null>(null);
  const events = data?.events ?? [];
  const byKey = new Map(events.map((o) => [occurrenceKey(o), o]));
  const weeks = Array.from({ length: 6 }, (_, w) => days.slice(w * 7, w * 7 + 7));

  return (
    <div className="glass flex min-h-0 flex-1 flex-col overflow-hidden p-1.5" data-testid="month-view">
      <div className={`grid gap-1 pb-1 text-center text-[11px] text-text-mute uppercase ${weekNumbers ? "grid-cols-[28px_repeat(7,minmax(0,1fr))]" : "grid-cols-7"}`}>
        {weekNumbers && <span />}
        {days.slice(0, 7).map((d) => (
          <span key={d}>{dayLabel(d, lang, { weekday: "short" })}</span>
        ))}
      </div>
      <div className="grid min-h-0 flex-1 grid-rows-6 gap-1">
        {weeks.map((week) => (
          <div key={week[0]} className={`grid min-h-0 gap-1 ${weekNumbers ? "grid-cols-[28px_repeat(7,minmax(0,1fr))]" : "grid-cols-7"}`}>
            {weekNumbers && <span className="pt-1 text-center text-[10px] text-text-mute">{isoWeek(week[0])}</span>}
            {week.map((day) => {
              const list = events.filter((o) => occursOn(o, day, tz));
              const shifts = (data?.shifts ?? []).filter((s) => s.date === day && s.mine && s.kind !== "off");
              const holiday = (data?.holidays ?? []).find((h) => h.date === day);
              return (
                <div
                  key={day}
                  data-day={day}
                  onClick={() => onCreateDay(day)}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setOver(day);
                  }}
                  onDragLeave={() => setOver(null)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setOver(null);
                    const taskId = Number(e.dataTransfer.getData("text/task"));
                    const task = (data?.tasks ?? []).find((item) => item.id === taskId);
                    if (task && onDropTask) {
                      onDropTask(task, day);
                      return;
                    }
                    const occ = byKey.get(e.dataTransfer.getData("text/occurrence"));
                    if (occ) {
                      const from = toLocal(occ.start, tz).slice(0, 10);
                      const delta = diffDays(day, from);
                      if (delta) onMoveDays(occ, delta);
                    }
                  }}
                  className={`flex min-h-[72px] min-w-0 cursor-pointer flex-col gap-[2px] overflow-hidden rounded-lg border p-1 ${day === today ? "border-glow/80" : "border-line/60"} ${sameMonth(day, month) ? "" : "opacity-45"} ${over === day ? "bg-accent/15" : "hover:bg-white/[0.03]"}`}
                >
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDayClick(day);
                      }}
                      className={`text-[12px] tabular-nums ${day === today ? "rounded-full bg-accent px-1.5 font-semibold text-white" : holiday ? "font-semibold text-warm" : "text-text-dim"}`}
                    >
                      {Number(day.slice(8))}
                    </button>
                    {shifts.map((s) => (
                      <span key={`${s.calendar_id}-${s.code}`} className="rounded px-1 text-[10px] font-bold" style={{ background: s.color, color: readableOn(s.color) }} title={s.name}>
                        {s.code}
                      </span>
                    ))}
                    {holiday && <span className="truncate text-[10px] text-warm">{lang === "pl" ? holiday.name_pl : holiday.name_en}</span>}
                    <span className="ml-auto">
                      <DayWeather day={day} weather={weather} compact={!sameMonth(day, month)} />
                    </span>
                  </div>
                  {list.slice(0, 3).map((o) => (
                    <Chip key={occurrenceKey(o)} occ={o} tz={tz} onOpen={() => onOpen(o)} draggable conflict={Boolean(data?.conflicts[occurrenceKey(o)])} rain={o.outdoor && (weather.get(day)?.precipitation ?? 0) >= 40} />
                  ))}
                  {(data?.tasks ?? [])
                    .filter((task) => !task.block_event_id && task.due.slice(0, 10) === day)
                    .slice(0, 2)
                    .map((task) => (
                      <button
                        key={task.id}
                        type="button"
                        draggable
                        data-testid="calendar-task"
                        onDragStart={(e: DragEvent) => {
                          e.dataTransfer.setData("text/task", String(task.id));
                          e.stopPropagation();
                        }}
                        onClick={(e) => e.stopPropagation()}
                        className="flex w-full items-center gap-1 truncate rounded border border-dashed border-line px-1 py-[1px] text-left text-[11px] text-text-dim"
                        title={t("cal.taskOnGrid")}
                      >
                        <span className="shrink-0">P{task.priority}</span>
                        <span className="truncate">{task.title}</span>
                      </button>
                    ))}
                  {list.length > 3 && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDayClick(day);
                      }}
                      className="text-left text-[10.5px] text-text-dim hover:text-text"
                    >
                      {t("cal.more", { n: list.length - 3 })}
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}

export function YearCalendar({ year, data, tz, today, onMonth }: { year: string; data?: ViewData; tz: string; today: Day; onMonth: (month: Day) => void }) {
  const lang = useLang();
  const busy = new Map<Day, number>();
  for (const o of data?.events ?? []) {
    const first = o.all_day ? o.start.slice(0, 10) : zoned(o.start, tz).day;
    const last = o.all_day ? addDays(o.end.slice(0, 10), -1) : zoned(o.end, tz).day;
    for (let d = first, i = 0; d <= last && i < 62; d = addDays(d, 1), i++) busy.set(d, (busy.get(d) ?? 0) + 1);
  }
  const months = Array.from({ length: 12 }, (_, i) => `${year}-${String(i + 1).padStart(2, "0")}-01`);
  return (
    <div className="grid gap-3 overflow-y-auto sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4" data-testid="year-calendar">
      {months.map((m) => (
        <button key={m} type="button" className="glass glass-hover p-3 text-left" onClick={() => onMonth(m)}>
          <div className="mb-1.5 text-[13px] font-semibold capitalize">{dayLabel(m, lang, { month: "long" })}</div>
          <div className="grid grid-cols-7 gap-[3px] text-center text-[10px]">
            {monthGrid(m).map((d) => {
              const count = busy.get(d) ?? 0;
              return (
                <span
                  key={d}
                  className={`relative flex h-[19px] items-center justify-center rounded-[4px] ${sameMonth(d, m) ? "" : "invisible"} ${d === today ? "ring-1 ring-glow" : ""}`}
                  style={count ? { background: `rgb(47 128 237 / ${Math.min(0.2 + count * 0.15, 0.8)})` } : undefined}
                >
                  {Number(d.slice(8))}
                </span>
              );
            })}
          </div>
        </button>
      ))}
    </div>
  );
}

export function AgendaList({ days, data, tz, today, onOpen }: { days: Day[]; data?: ViewData; tz: string; today: Day; onOpen: (occ: Occurrence) => void }) {
  const t = useT();
  const lang = useLang();
  if (!data) return <Loading />;
  const rows = days
    .map((day) => ({
      day,
      events: data.events.filter((o) => occursOn(o, day, tz)),
      shifts: data.shifts.filter((s) => s.date === day && s.mine && s.kind !== "off"),
      holidays: data.holidays.filter((h) => h.date === day),
      tasks: (data.tasks ?? []).filter((task) => !task.block_event_id && task.due.slice(0, 10) === day),
    }))
    .filter((r) => r.events.length || r.shifts.length || r.holidays.length || r.tasks.length);
  if (!rows.length) return <p className="glass p-5 text-[13px] text-text-dim">{t("cal.agenda.empty")}</p>;
  return (
    <ol className="glass divide-y divide-line/60 overflow-y-auto px-3" data-testid="agenda">
      {rows.map((r) => (
        <li key={r.day} className={`flex gap-4 py-2.5 ${r.day === today ? "bg-accent/[0.06]" : ""}`}>
          <div className="w-24 shrink-0 text-[12.5px]">
            <div className="font-semibold capitalize">{dayLabel(r.day, lang, { weekday: "long" })}</div>
            <div className="text-text-dim">{dayLabel(r.day, lang, { day: "numeric", month: "short" })}</div>
          </div>
          <div className="min-w-0 flex-1 space-y-1">
            {r.holidays.map((h) => (
              <div key={h.name_en} className="text-[12px] text-warm">
                {lang === "pl" ? h.name_pl : h.name_en}
              </div>
            ))}
            {r.shifts.map((s) => (
              <div key={`${s.calendar_id}-${s.code}`} className="flex items-center gap-2 text-[12.5px] text-text-dim">
                <span className="rounded px-1 text-[10.5px] font-bold" style={{ background: s.color, color: readableOn(s.color) }}>
                  {s.code}
                </span>
                {s.name} {s.start && s.end ? `${formatTime(s.start, tz, lang)}–${formatTime(s.end, tz, lang)}` : ""}
              </div>
            ))}
            {r.tasks.map((task) => (
              <div key={task.id} className="flex items-center gap-2 text-[12.5px] text-text-dim" data-testid="calendar-task">
                <span className="w-24 shrink-0">{t("cal.taskOnGrid")}</span>
                <span className="truncate">P{task.priority} {task.title}</span>
              </div>
            ))}
            {r.events.map((o) => (
              <button key={occurrenceKey(o)} type="button" onClick={() => onOpen(o)} className="flex w-full items-center gap-2 rounded px-1 py-0.5 text-left text-[13px] hover:bg-white/5">
                <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: o.color }} />
                <span className="w-24 shrink-0 text-text-dim tabular-nums">{o.all_day ? t("cal.allDay") : `${formatTime(o.start, tz, lang)}–${formatTime(o.end, tz, lang)}`}</span>
                <span className="truncate font-medium">{o.summary}</span>
                {o.location && <span className="truncate text-text-dim">· {o.location}</span>}
                {data.conflicts[occurrenceKey(o)] && <TriangleAlert className="h-3.5 w-3.5 shrink-0 text-warm" aria-label={t("cal.conflict")} />}
              </button>
            ))}
          </div>
        </li>
      ))}
    </ol>
  );
}
