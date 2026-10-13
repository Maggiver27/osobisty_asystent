import { Lock, Repeat, TriangleAlert } from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";

import { readableOn } from "../shifts/common";
import { instantFor, localString, occurrenceKey, zoned, type Occurrence, type ViewData } from "../../lib/calendar";
import { addDays, dayLabel, type Day } from "../../lib/days";
import { useLang, useT } from "../../lib/i18n";
import { DayWeather, type DailyWeather } from "./DayWeather";
import { coversDay, layoutDay, segmentFor, snap } from "./util";

const HOUR = 48; // px na godzinę
const MIN = HOUR / 60;

export type Draft = { start: string; end: string; allDay: boolean };

type Props = {
  days: Day[];
  data?: ViewData;
  tz: string;
  secondTz?: string;
  today: Day;
  now: Date;
  weather: DailyWeather;
  onCreate: (draft: Draft) => void;
  onOpen: (occ: Occurrence) => void;
  onMove: (occ: Occurrence, start: string, end: string) => void;
  onDayClick: (day: Day) => void;
  onDropTask?: (taskId: number, day: Day, minutes: number) => void;
};

type Drag =
  | { kind: "create"; day: Day; from: number; to: number }
  | { kind: "move"; occ: Occurrence; grabOffset: number; day: Day; start: number; length: number; moved: boolean }
  | { kind: "resize"; occ: Occurrence; day: Day; start: number; end: number };

export function TimeGrid({ days, data, tz, secondTz, today, now, weather, onCreate, onOpen, onMove, onDayClick, onDropTask }: Props) {
  const lang = useLang();
  const scroller = useRef<HTMLDivElement>(null);
  const columns = useRef<Map<Day, HTMLDivElement>>(new Map());
  const [drag, setDrag] = useState<Drag | null>(null);
  const dragRef = useRef<Drag | null>(null);
  dragRef.current = drag;

  // Na start przewijamy do 7:00 (albo do „teraz”, jeśli dziś jest w widoku i jest później).
  useLayoutEffect(() => {
    const nowMinutes = days.includes(today) ? zoned(now, tz).minutes : 0;
    scroller.current?.scrollTo({ top: Math.max(7 * HOUR, nowMinutes * MIN - 3 * HOUR) });
    // Tylko przy zmianie zakresu dni (nie przy każdym odświeżeniu danych).
  }, [days.join(",")]);

  const events = data?.events ?? [];
  const allDayEvents = (day: Day) => events.filter((o) => coversDay(o, day));
  const holidays = (day: Day) => (data?.holidays ?? []).filter((h) => h.date === day);
  const fullDayShifts = (day: Day) => (data?.shifts ?? []).filter((s) => !s.start && s.date === day && s.kind !== "off");

  function pointerToMinutes(day: Day, clientY: number): number {
    const column = columns.current.get(day);
    if (!column) return 0;
    const rect = column.getBoundingClientRect();
    return Math.max(0, Math.min(1440, (clientY - rect.top) / MIN));
  }

  function dayUnderPointer(clientX: number): Day | null {
    for (const [day, el] of columns.current) {
      const r = el.getBoundingClientRect();
      if (clientX >= r.left && clientX <= r.right) return day;
    }
    return null;
  }

  useEffect(() => {
    if (!drag) return;
    const move = (e: PointerEvent) => {
      const current = dragRef.current;
      if (!current) return;
      const day = dayUnderPointer(e.clientX) ?? current.day;
      const minutes = pointerToMinutes(day, e.clientY);
      if (current.kind === "create") setDrag({ ...current, to: snap(minutes) });
      else if (current.kind === "resize") setDrag({ ...current, end: Math.max(current.start + 15, snap(minutes)) });
      else {
        const start = snap(Math.min(1440 - 15, Math.max(0, minutes - current.grabOffset)));
        setDrag({ ...current, day, start, moved: current.moved || start !== current.start || day !== current.day });
      }
    };
    const up = () => {
      const current = dragRef.current;
      setDrag(null);
      if (!current) return;
      if (current.kind === "create") {
        const a = Math.min(current.from, current.to);
        const b = Math.max(current.from, current.to);
        const end = b - a < 15 ? a + 60 : b; // klik = godzina, przeciągnięcie = zaznaczony czas
        onCreate({ start: localString(current.day, a), end: endString(current.day, end), allDay: false });
      } else if (current.kind === "resize") {
        onMove(current.occ, toLocalStart(current.occ, tz), endString(current.day, current.end));
      } else if (current.moved) {
        onMove(current.occ, localString(current.day, current.start), endString(current.day, current.start + current.length));
      } else {
        onOpen(current.occ);
      }
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up, { once: true });
    return () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
  }, [drag !== null]);

  function startCreate(day: Day, e: ReactPointerEvent) {
    if (e.button !== 0) return;
    if (e.pointerType === "touch") {
      // Na telefonie: dotknięcie = nowe wydarzenie na godzinę (przewijanie palcem zostaje wolne).
      const minutes = snap(pointerToMinutes(day, e.clientY), 30);
      onCreate({ start: localString(day, minutes), end: endString(day, minutes + 60), allDay: false });
      return;
    }
    const minutes = snap(pointerToMinutes(day, e.clientY));
    setDrag({ kind: "create", day, from: minutes, to: minutes });
  }

  function startMove(occ: Occurrence, day: Day, start: number, e: ReactPointerEvent) {
    e.stopPropagation();
    if (e.pointerType === "touch" || e.button !== 0) {
      onOpen(occ);
      return;
    }
    const s = zoned(occ.start, tz);
    const length = Math.round((new Date(occ.end).getTime() - new Date(occ.start).getTime()) / 60_000);
    const startOnDay = s.day === day ? s.minutes : start;
    setDrag({ kind: "move", occ, grabOffset: pointerToMinutes(day, e.clientY) - startOnDay, day, start: startOnDay, length, moved: false });
  }

  function startResize(occ: Occurrence, day: Day, start: number, e: ReactPointerEvent) {
    e.stopPropagation();
    if (e.pointerType === "touch") return;
    setDrag({ kind: "resize", occ, day, start, end: pointerToMinutes(day, e.clientY) });
  }

  const hours = Array.from({ length: 24 }, (_, h) => h);
  const nowZoned = zoned(now, tz);
  const secondLabel = (h: number) =>
    secondTz
      ? new Intl.DateTimeFormat(lang === "pl" ? "pl-PL" : "en-GB", { hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: secondTz }).format(instantFor(days[0], h * 60, tz))
      : "";
  const gutter = secondTz ? "grid-cols-[44px_44px_1fr]" : "grid-cols-[52px_1fr]";
  const colTemplate = { gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))` };

  return (
    <div className="glass flex min-h-0 flex-1 flex-col overflow-hidden" data-testid="time-grid">
      {/* nagłówki dni + wydarzenia całodniowe */}
      <div className={`grid ${gutter} border-b border-line`}>
        {secondTz && <div className="px-1 pt-2 text-[10px] text-text-mute">{secondTz.split("/").at(-1)}</div>}
        <div className="px-1 pt-2 text-[10px] text-text-mute">{tz.split("/").at(-1)}</div>
        <div className="grid" style={colTemplate}>
          {days.map((day) => (
            <div key={day} className="min-w-0 border-l border-line/60 px-1.5 py-1.5">
              <div className="flex items-start justify-between gap-1">
              <button type="button" onClick={() => onDayClick(day)} className={`flex text-left ${days.length > 3 ? "flex-col items-start sm:flex-row sm:items-baseline sm:gap-1.5" : "items-baseline gap-1.5"}`}>
                {/* Wąski ekran i wiele dni: sama litera dnia nad numerem, żeby nagłówki się nie nakładały. */}
                <span className={`text-[11px] text-text-dim uppercase ${days.length > 3 ? "hidden sm:inline" : ""}`}>{dayLabel(day, lang, { weekday: "short" })}</span>
                {days.length > 3 && <span className="text-[11px] text-text-dim uppercase sm:hidden">{dayLabel(day, lang, { weekday: "narrow" })}</span>}
                <span className={`text-[17px] tabular-nums ${day === today ? "rounded-full bg-accent px-1.5 font-semibold text-white" : ""}`}>{Number(day.slice(8))}</span>
              </button>
              <span className={days.length > 7 ? "hidden lg:inline-flex" : days.length > 3 ? "hidden sm:inline-flex" : "inline-flex"}>
                <DayWeather day={day} weather={weather} compact={days.length > 7} />
              </span>
              </div>
              <div className="mt-1 space-y-0.5">
                {holidays(day).map((h) => (
                  <div key={h.region + h.name_en} className="truncate rounded px-1 text-[10.5px] text-warm" title={lang === "pl" ? h.name_pl : h.name_en}>
                    {lang === "pl" ? h.name_pl : h.name_en}
                  </div>
                ))}
                {fullDayShifts(day).map((s) => (
                  <div key={`${s.calendar_id}-${s.code}`} className="truncate rounded px-1 text-[10.5px]" style={{ background: `${s.color}33`, color: s.color }}>
                    {s.code} · {s.name}
                  </div>
                ))}
                {allDayEvents(day).map((o) => (
                  <button
                    key={occurrenceKey(o)}
                    type="button"
                    onClick={() => onOpen(o)}
                    className="block w-full truncate rounded px-1 text-left text-[11px] font-medium"
                    style={{ background: o.color, color: readableOn(o.color) }}
                    title={o.summary}
                  >
                    {o.summary}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div ref={scroller} className="min-h-0 flex-1 overflow-y-auto">
        <div className={`grid ${gutter}`}>
          {secondTz && (
            <div className="relative" style={{ height: 24 * HOUR }}>
              {hours.map((h) => (
                <span key={h} className="absolute right-1 -translate-y-1/2 text-[10px] text-text-mute tabular-nums" style={{ top: h * HOUR }}>
                  {h ? secondLabel(h) : ""}
                </span>
              ))}
            </div>
          )}
          <div className="relative" style={{ height: 24 * HOUR }}>
            {hours.map((h) => (
              <span key={h} className="absolute right-1.5 -translate-y-1/2 text-[10.5px] text-text-dim tabular-nums" style={{ top: h * HOUR }}>
                {h ? `${String(h).padStart(2, "0")}:00` : ""}
              </span>
            ))}
          </div>
          <div className="relative grid" style={{ ...colTemplate, height: 24 * HOUR }}>
            {days.map((day) => (
              <DayColumn
                key={day}
                day={day}
                data={data}
                tz={tz}
                isToday={day === today}
                nowMinutes={day === nowZoned.day ? nowZoned.minutes : null}
                drag={drag}
                register={(el) => (el ? columns.current.set(day, el) : columns.current.delete(day))}
                onPointerDown={(e) => startCreate(day, e)}
                onEventDown={startMove}
                onResizeDown={startResize}
                onOpen={onOpen}
                onDropTask={onDropTask}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function endString(day: Day, minutes: number): string {
  return minutes >= 1440 ? localString(addDays(day, 1), minutes - 1440) : localString(day, minutes);
}

function toLocalStart(occ: Occurrence, tz: string): string {
  const s = zoned(occ.start, tz);
  return localString(s.day, s.minutes);
}

type ColumnProps = {
  day: Day;
  data?: ViewData;
  tz: string;
  isToday: boolean;
  nowMinutes: number | null;
  drag: Drag | null;
  register: (el: HTMLDivElement | null) => void;
  onPointerDown: (e: ReactPointerEvent) => void;
  onEventDown: (occ: Occurrence, day: Day, start: number, e: ReactPointerEvent) => void;
  onResizeDown: (occ: Occurrence, day: Day, start: number, e: ReactPointerEvent) => void;
  onOpen: (occ: Occurrence) => void;
  onDropTask?: (taskId: number, day: Day, minutes: number) => void;
};

function DayColumn({ day, data, tz, isToday, nowMinutes, drag, register, onPointerDown, onEventDown, onResizeDown, onOpen, onDropTask }: ColumnProps) {
  const t = useT();
  const segments = layoutDay(
    (data?.events ?? [])
      .map((occ) => {
        const seg = segmentFor(occ, day, tz);
        return seg ? { occ, ...seg } : null;
      })
      .filter((x): x is NonNullable<typeof x> => x !== null),
  );
  const shiftBlocks = (data?.shifts ?? [])
    .filter((s) => s.start && s.end && s.kind !== "off")
    .map((s) => {
      const seg = segmentFor({ start: s.start!, end: s.end!, all_day: false } as Occurrence, day, tz);
      return seg ? { shift: s, ...seg } : null;
    })
    .filter((x): x is NonNullable<typeof x> => x !== null);
  const sleep = (data?.sleep ?? [])
    .map((s) => segmentFor({ start: s.start, end: s.end, all_day: false } as Occurrence, day, tz))
    .filter((x): x is NonNullable<typeof x> => x !== null);

  return (
    <div
      ref={register}
      data-day={day}
      onPointerDown={onPointerDown}
      onDragOver={(e) => {
        if ([...e.dataTransfer.types].includes("text/task")) e.preventDefault();
      }}
      onDrop={(e) => {
        const taskId = Number(e.dataTransfer.getData("text/task"));
        if (!taskId || !onDropTask) return;
        e.preventDefault();
        e.stopPropagation();
        const rect = e.currentTarget.getBoundingClientRect();
        onDropTask(taskId, day, snap(((e.clientY - rect.top) / MIN) | 0));
      }}
      className={`relative border-l border-line/60 ${isToday ? "bg-accent/[0.05]" : ""}`}
      style={{ backgroundImage: `repeating-linear-gradient(to bottom, transparent 0, transparent ${HOUR - 1}px, rgb(80 160 255 / 0.10) ${HOUR - 1}px, rgb(80 160 255 / 0.10) ${HOUR}px)` }}
    >
      {shiftBlocks.map(({ shift, start, end }) => (
        <div
          key={`${shift.calendar_id}-${shift.code}-${start}`}
          className={`pointer-events-none absolute right-0 rounded-sm ${shift.mine ? "left-0" : "left-[85%]"}`}
          style={{ top: start * MIN, height: (end - start) * MIN, background: `repeating-linear-gradient(135deg, ${shift.color}22 0 6px, ${shift.color}11 6px 12px)`, boxShadow: `inset 3px 0 0 ${shift.color}` }}
          title={`${shift.name} (${shift.code})`}
        >
          {shift.mine && <span className="absolute top-0.5 left-1.5 text-[10px] font-semibold" style={{ color: shift.color }}>{shift.code}</span>}
        </div>
      ))}
      {sleep.map((s) => (
        <div key={s.start} className="pointer-events-none absolute inset-x-0 bg-violet/10" style={{ top: s.start * MIN, height: (s.end - s.start) * MIN }} title={t("cal.sleep")}>
          <span className="absolute right-1 bottom-0.5 text-[9.5px] text-violet/80">{t("cal.sleep")}</span>
        </div>
      ))}
      {segments.flatMap((seg) => {
        // Bufor przed i po (dojazd, przygotowanie): kreskowany pas w kolumnie wydarzenia.
        const width = 100 / seg.cols;
        const pos = { left: `calc(${seg.col * width}% + 1px)`, width: `calc(${width}% - 3px)` };
        const hatch = `repeating-linear-gradient(45deg, ${seg.occ.color}55 0 4px, transparent 4px 8px)`;
        const bands = [];
        if (seg.occ.travel_minutes > 0 && !seg.continuesBefore) {
          const top = Math.max(0, seg.start - seg.occ.travel_minutes);
          bands.push({ key: "travel", top, height: seg.start - top });
        }
        if (seg.occ.buffer_before > 0 && !seg.continuesBefore) {
          const top = Math.max(0, seg.start - seg.occ.buffer_before - (seg.occ.travel_minutes || 0));
          bands.push({ key: "before", top, height: seg.start - (seg.occ.travel_minutes || 0) - top });
        }
        if (seg.occ.buffer_after > 0 && !seg.continuesAfter) {
          bands.push({ key: "after", top: seg.end, height: Math.min(1440, seg.end + seg.occ.buffer_after) - seg.end });
        }
        return bands
          .filter((b) => b.height > 0)
          .map((b) => (
            <div
              key={`${occurrenceKey(seg.occ)}-${day}-${b.key}`}
              data-testid="event-buffer"
              className="pointer-events-none absolute rounded-sm"
              style={{ ...pos, top: b.top * MIN, height: b.height * MIN, background: hatch }}
              title={`${t("cal.buffer")}: ${b.height} min`}
            />
          ));
      })}
      {segments.map((seg) => {
        const key = occurrenceKey(seg.occ);
        const conflict = (data?.conflicts ?? {})[key];
        const moving = drag?.kind === "move" && occurrenceKey(drag.occ) === key && drag.moved;
        const resizing = drag?.kind === "resize" && occurrenceKey(drag.occ) === key && drag.day === day;
        const end = resizing ? drag.end : seg.end;
        const width = 100 / seg.cols;
        return (
          <div
            key={`${key}-${day}`}
            role="button"
            tabIndex={0}
            aria-label={seg.occ.summary}
            data-testid="event-block"
            onPointerDown={(e) => onEventDown(seg.occ, day, seg.start, e)}
            onKeyDown={(e) => e.key === "Enter" && onOpen(seg.occ)}
            className={`absolute overflow-hidden rounded-md px-1.5 py-0.5 text-[11.5px] leading-tight shadow-sm select-none ${moving ? "opacity-40" : ""} ${seg.occ.status === "tentative" ? "border border-dashed border-white/70" : ""} ${seg.occ.busy === "free" ? "opacity-75" : ""}`}
            style={{
              top: seg.start * MIN,
              height: Math.max(18, (end - seg.start) * MIN - 2),
              left: `calc(${seg.col * width}% + 1px)`,
              width: `calc(${width}% - 3px)`,
              background: seg.occ.color,
              color: readableOn(seg.occ.color),
            }}
          >
            <div className="flex items-center gap-1 font-semibold">
              {seg.occ.privacy === "private" && <Lock className="h-3 w-3 shrink-0" />}
              {seg.occ.recurring && <Repeat className="h-3 w-3 shrink-0 opacity-80" />}
              {conflict && <TriangleAlert className="h-3 w-3 shrink-0" aria-label={t("cal.conflict")} />}
              <span className="truncate">{seg.occ.summary}</span>
            </div>
            {end - seg.start >= 45 && seg.occ.location && <div className="truncate opacity-85">{seg.occ.location}</div>}
            <span className="absolute inset-x-0 bottom-0 h-1.5 cursor-ns-resize" onPointerDown={(e) => onResizeDown(seg.occ, day, seg.start, e)} />
          </div>
        );
      })}
      {drag?.kind === "move" && drag.moved && drag.day === day && (
        <div className="pointer-events-none absolute inset-x-0.5 rounded-md border-2 border-dashed border-glow bg-glow/20" style={{ top: drag.start * MIN, height: drag.length * MIN }}>
          <span className="px-1 text-[11px] font-semibold">{drag.occ.summary}</span>
        </div>
      )}
      {drag?.kind === "create" && drag.day === day && (
        <div className="pointer-events-none absolute inset-x-0.5 rounded-md border-2 border-glow bg-accent/40" style={{ top: Math.min(drag.from, drag.to) * MIN, height: Math.max(15, Math.abs(drag.to - drag.from)) * MIN }} />
      )}
      {nowMinutes !== null && (
        <div className="pointer-events-none absolute inset-x-0 z-10 h-0.5 bg-hot" style={{ top: nowMinutes * MIN }}>
          <span className="absolute -top-1 -left-1 h-2.5 w-2.5 rounded-full bg-hot" />
        </div>
      )}
    </div>
  );
}
