import { ChevronLeft, ChevronRight, Paintbrush, RotateCcw, StickyNote, TriangleAlert } from "lucide-react";
import { useEffect, useRef, useState, type PointerEvent } from "react";

import { ErrorText, Toggle } from "../../components/Form";
import { capitalize, dayKey } from "../../lib/format";
import { addMonths, dayLabel, monthGrid, monthStart, ranges, sameMonth, type Day } from "../../lib/days";
import { useLang, useT } from "../../lib/i18n";
import { shiftApi, useSchedule, useShiftActions, type ScheduleDay, type ShiftCalendar } from "../../lib/shifts";
import { CodeBadge, hours, readableOn, shortHours } from "./common";
import { DayDialog } from "./DayDialog";

const RESTORE = "";

type Props = { calendars: ShiftCalendar[]; active: ShiftCalendar; tz: string; month: Day; setMonth: (m: Day) => void };

export function MonthView({ calendars, active, tz, month, setMonth }: Props) {
  const t = useT();
  const lang = useLang();
  const today = dayKey(new Date(), tz);
  const [showAll, setShowAll] = useState(true);
  const grid = monthGrid(month);
  const schedule = useSchedule(grid[0], grid[41], showAll ? undefined : [active.id]);
  const actions = useShiftActions();

  // Malowanie: wybrany „pędzel” (kod zmiany albo powrót do wzorca) nakładany kliknięciem lub przeciągnięciem.
  const [brush, setBrush] = useState<string | null>(null);
  const [painted, setPainted] = useState<Record<Day, string>>({});
  const stroke = useRef<Set<Day>>(new Set());
  const dragging = useRef(false);
  const [openDay, setOpenDay] = useState<Day | null>(null);

  const byDay = new Map((schedule.data?.days ?? []).map((d) => [d.date, d]));
  const warnings = new Map((schedule.data?.warnings ?? []).map((w) => [w.day, w.rest_minutes]));
  const typeColor = new Map(active.types.map((type) => [type.code, type.color]));
  const order = new Map(calendars.map((c, i) => [c.id, c.id === active.id ? -1 : i]));

  function paint(day: Day) {
    if (brush === null) return;
    stroke.current.add(day);
    setPainted((p) => ({ ...p, [day]: brush }));
  }

  async function commit() {
    if (!dragging.current) return;
    dragging.current = false;
    const days = [...stroke.current];
    stroke.current = new Set();
    if (!days.length || brush === null) return;
    await actions.run(async () => {
      for (const [first, last] of ranges(days)) {
        if (brush === RESTORE) {
          for (const day of days.filter((d) => d >= first && d <= last)) await shiftApi.clearDay(active.id, day);
        } else {
          await shiftApi.addOverrides(active.id, { first, last, code: brush });
        }
      }
    });
    setPainted({});
  }

  useEffect(() => {
    const end = () => void commit();
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", end);
    return () => {
      window.removeEventListener("pointerup", end);
      window.removeEventListener("pointercancel", end);
    };
  });

  function onPointerDown(day: Day, e: PointerEvent<HTMLButtonElement>) {
    if (brush === null) return;
    e.preventDefault();
    // Dotyk „przykleja” wskaźnik do pierwszej komórki; zwalniamy go, żeby przeciąganie malowało kolejne dni.
    e.currentTarget.releasePointerCapture?.(e.pointerId);
    dragging.current = true;
    paint(day);
  }

  const monthTitle = capitalize(dayLabel(month, lang, { month: "long", year: "numeric" }));
  const weekdays = grid.slice(0, 7).map((d) => dayLabel(d, lang, { weekday: "short" }));

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className="icon-btn" onClick={() => setMonth(addMonths(month, -1))} aria-label={t("sh.prevMonth")}>
          <ChevronLeft className="h-4 w-4" />
        </button>
        <h2 className="min-w-[170px] text-center font-display text-[20px] font-light tracking-wide" data-testid="month-title">
          {monthTitle}
        </h2>
        <button type="button" className="icon-btn" onClick={() => setMonth(addMonths(month, 1))} aria-label={t("sh.nextMonth")}>
          <ChevronRight className="h-4 w-4" />
        </button>
        <button type="button" className="btn-ghost px-3 py-1.5 text-[12.5px]" onClick={() => setMonth(monthStart(today))}>
          {t("common.today")}
        </button>
        {calendars.length > 1 && (
          <div className="ml-2">
            <Toggle label={t("sh.showAll")} checked={showAll} onChange={setShowAll} />
          </div>
        )}
        <button
          type="button"
          className={`ml-auto ${brush !== null ? "btn-primary" : "btn-ghost"} px-3 py-1.5 text-[12.5px]`}
          aria-pressed={brush !== null}
          onClick={() => setBrush(brush === null ? (active.types[0]?.code ?? RESTORE) : null)}
        >
          <Paintbrush className="h-4 w-4" /> {brush !== null ? t("sh.paint.stop") : t("sh.paint")}
        </button>
      </div>

      {brush !== null && (
        <div className="glass flex flex-wrap items-center gap-2 p-2.5" role="toolbar" aria-label={t("sh.paint.palette")}>
          <span className="px-1 text-[12.5px] text-text-dim">{t("sh.paint.hint", { calendar: active.name })}</span>
          {active.types.map((type) => (
            <button
              key={type.id}
              type="button"
              aria-pressed={brush === type.code}
              onClick={() => setBrush(type.code)}
              className={`flex items-center gap-1.5 rounded-lg border px-2 py-1 text-[12.5px] transition ${brush === type.code ? "border-glow bg-accent/20" : "border-line hover:border-line-strong"}`}
            >
              <CodeBadge code={type.code} color={type.color} size="sm" /> {type.name}
            </button>
          ))}
          <button
            type="button"
            aria-pressed={brush === RESTORE}
            onClick={() => setBrush(RESTORE)}
            className={`flex items-center gap-1.5 rounded-lg border px-2 py-1 text-[12.5px] transition ${brush === RESTORE ? "border-glow bg-accent/20" : "border-line hover:border-line-strong"}`}
          >
            <RotateCcw className="h-3.5 w-3.5" /> {t("sh.paint.restore")}
          </button>
        </div>
      )}
      <ErrorText>{actions.error}</ErrorText>

      <div className="glass overflow-hidden p-1.5 sm:p-2">
        <div className="grid grid-cols-7 gap-1 pb-1 text-center text-[11px] tracking-wide text-text-mute uppercase sm:gap-1.5">
          {weekdays.map((w) => (
            <span key={w}>{w}</span>
          ))}
        </div>
        <div className={`grid grid-cols-7 gap-1 sm:gap-1.5 ${brush !== null ? "touch-none select-none" : ""}`} role="grid" aria-label={monthTitle} data-testid="month-grid">
          {grid.map((day) => (
            <Cell
              key={day}
              day={day}
              data={byDay.get(day)}
              today={day === today}
              outside={!sameMonth(day, month)}
              rest={warnings.get(day)}
              painted={painted[day]}
              paintColor={painted[day] ? typeColor.get(painted[day]) : undefined}
              order={order}
              tz={tz}
              onPointerDown={(e) => onPointerDown(day, e)}
              onPointerEnter={() => dragging.current && paint(day)}
              onClick={() => brush === null && setOpenDay(day)}
              onKeyPaint={() => {
                dragging.current = true;
                paint(day);
                void commit();
              }}
              painting={brush !== null}
            />
          ))}
        </div>
      </div>

      <Legend calendar={active} />

      {openDay && <DayDialog day={openDay} data={byDay.get(openDay)} calendars={calendars} active={active} tz={tz} onClose={() => setOpenDay(null)} />}
    </div>
  );
}

type CellProps = {
  day: Day;
  data?: ScheduleDay;
  today: boolean;
  outside: boolean;
  rest?: number;
  painted?: string;
  paintColor?: string;
  order: Map<number, number>;
  tz: string;
  painting: boolean;
  onPointerDown: (e: PointerEvent<HTMLButtonElement>) => void;
  onPointerEnter: () => void;
  onClick: () => void;
  onKeyPaint: () => void;
};

function Cell({ day, data, today, outside, rest, painted, paintColor, order, tz, painting, onPointerDown, onPointerEnter, onClick, onKeyPaint }: CellProps) {
  const t = useT();
  const lang = useLang();
  // Wolne ze wzorca to pusta komórka; widać tylko wolne ustawione ręcznie.
  const shifts = (data?.shifts ?? [])
    .filter((s) => s.kind !== "off" || s.source === "override")
    .sort((a, b) => (order.get(a.calendar_id) ?? 0) - (order.get(b.calendar_id) ?? 0));
  const holiday = data?.holidays[0];
  const holidayName = holiday ? (lang === "pl" ? holiday.name_pl : holiday.name_en) : "";
  const described = [
    dayLabel(day, lang, { weekday: "long", day: "numeric", month: "long" }),
    holidayName,
    ...shifts.map((s) => `${s.name} ${hours(s, tz, lang)}`.trim()),
    data?.note ? t("sh.note") : "",
  ]
    .filter(Boolean)
    .join(", ");

  return (
    <button
      type="button"
      role="gridcell"
      aria-label={described}
      data-day={day}
      onPointerDown={onPointerDown}
      onPointerEnter={onPointerEnter}
      onClick={onClick}
      onKeyDown={(e) => {
        if (painting && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          onKeyPaint();
        }
      }}
      className={`relative flex min-h-[62px] flex-col gap-0.5 rounded-lg border p-1 text-left transition sm:min-h-[92px] sm:p-1.5 ${
        today ? "border-glow/80 shadow-[0_0_0_1px_rgb(56_189_248/0.4)]" : "border-line/70"
      } ${outside ? "opacity-45" : ""} ${painting ? "cursor-crosshair" : "hover:border-line-strong hover:bg-white/[0.03]"}`}
    >
      <span className="flex items-center gap-1">
        <span className={`text-[12px] tabular-nums sm:text-[13px] ${holiday ? "font-semibold text-warm" : today ? "font-semibold text-glow" : "text-text-dim"}`}>
          {Number(day.slice(8))}
        </span>
        {data?.note && <StickyNote className="h-3 w-3 text-text-dim" aria-hidden />}
        {rest !== undefined && <TriangleAlert className="h-3 w-3 text-warm" aria-label={t("sh.restWarning", { hours: Math.floor(rest / 60) })} />}
      </span>
      {holidayName && <span className="hidden truncate text-[10px] leading-tight text-warm/90 sm:block">{holidayName}</span>}
      {painted !== undefined ? (
        <span
          className="flex items-center justify-center rounded-md border border-dashed border-glow/70 py-0.5 text-[12px] font-bold"
          style={paintColor ? { background: paintColor, color: readableOn(paintColor) } : undefined}
        >
          {painted || <RotateCcw className="h-3 w-3" />}
        </span>
      ) : (
        shifts.slice(0, 3).map((s, i) => (
          <span
            key={`${s.calendar_id}-${s.code}-${i}`}
            className={`flex items-center gap-1 overflow-hidden rounded-md px-1 py-0.5 text-[11px] leading-tight ${order.get(s.calendar_id) === -1 ? "" : "opacity-70"}`}
            style={{ background: `${s.color}2e`, boxShadow: `inset 3px 0 0 ${s.color}` }}
            title={`${s.name} ${hours(s, tz, lang)}${s.note ? ` · ${s.note}` : ""}`}
          >
            <span className="font-bold" style={{ color: s.kind === "off" ? undefined : s.color }}>
              {s.code}
            </span>
            {s.icon && <span aria-hidden>{s.icon}</span>}
            {s.start && <span className="hidden truncate text-text-dim md:inline">{shortHours(s, tz, lang)}</span>}
            {(s.source === "override" || s.swap) && <span className="ml-auto h-1.5 w-1.5 shrink-0 rounded-full bg-glow" aria-hidden />}
          </span>
        ))
      )}
    </button>
  );
}

function Legend({ calendar }: { calendar: ShiftCalendar }) {
  const t = useT();
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-1 text-[12px] text-text-dim">
      {calendar.types.map((type) => (
        <span key={type.id} className="flex items-center gap-1.5">
          <CodeBadge code={type.code} color={type.color} size="sm" /> {type.icon} {type.name}
          {type.start && type.end && <span className="text-text-mute">{`${type.start}–${type.end}`}</span>}
        </span>
      ))}
      <span className="flex items-center gap-1.5">
        <span className="h-1.5 w-1.5 rounded-full bg-glow" /> {t("sh.legend.changed")}
      </span>
      <span className="flex items-center gap-1.5">
        <TriangleAlert className="h-3 w-3 text-warm" /> {t("sh.legend.rest")}
      </span>
    </div>
  );
}
