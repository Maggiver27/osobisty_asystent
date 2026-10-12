import { BatteryLow, Moon, Zap } from "lucide-react";
import { useRef, useState, type PointerEvent as ReactPointerEvent } from "react";

import { Loading } from "../../components/States";
import { addDays, dayLabel, diffDays, type Day } from "../../lib/days";
import { useLang, useT } from "../../lib/i18n";
import { useSchedule as useRotaSchedule } from "../../lib/shifts";
import { dueDay, minutesLabel, taskApi, usePlan, useSchedule, type Task } from "../../lib/tasks";
import { readableOn } from "../shifts/common";
import { TaskRow } from "./TaskRow";
import { toggle } from "./Views";

type Run = <R>(fn: () => Promise<R>) => Promise<R | undefined>;

const DAY_W = 34;

/** Oś czasu projektu (Gantt): prognoza z zależności, ścieżka krytyczna na czerwono, plan bazowy pod paskiem. */
export function ProjectGantt({ projectId, today, run, onOpen }: { projectId: number; today: Day; run: Run; onOpen: (id: number) => void }) {
  const t = useT();
  const lang = useLang();
  const schedule = useSchedule(projectId);
  const [drag, setDrag] = useState<{ id: number; x: number; delta: number } | null>(null);
  const area = useRef<HTMLDivElement>(null);
  if (schedule.isPending) return <Loading />;
  const data = schedule.data;
  if (!data || !data.items.length) return <p className="py-6 text-center text-[13px] text-text-dim">{t("t.gantt.empty")}</p>;
  const first = [data.start, ...data.items.map((i) => i.baseline_start ?? i.start)].sort()[0];
  const last = [data.forecast_end, data.due_date ?? data.forecast_end, ...data.items.map((i) => i.baseline_due ?? i.end)].sort().at(-1)!;
  const start = addDays(first, -1);
  const days = Array.from({ length: Math.min(370, diffDays(last, start) + 3) }, (_, i) => addDays(start, i));
  const x = (day: Day) => diffDays(day, start) * DAY_W;

  function down(id: number, e: ReactPointerEvent) {
    if (e.button !== 0) return;
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
    setDrag({ id, x: e.clientX, delta: 0 });
  }
  function move(e: ReactPointerEvent) {
    if (drag) setDrag({ ...drag, delta: Math.round((e.clientX - drag.x) / DAY_W) });
  }
  async function up() {
    if (!drag) return;
    const item = data!.items.find((i) => i.id === drag.id)!;
    const delta = drag.delta;
    setDrag(null);
    if (!delta) return onOpen(item.id);
    // przesunięcie paska = nowy start i termin (zachowuje długość)
    await run(() => taskApi.update(item.id, { start_date: addDays(item.start, delta), due: addDays(item.end, delta) }));
  }

  return (
    <div className="space-y-2" data-testid="gantt">
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[12.5px] text-text-dim">
        <span>{t("t.project.forecast", { day: dayLabel(data.forecast_end, lang, { day: "numeric", month: "long", year: "numeric" }) })}</span>
        {data.delay_days > 0 && <span className="text-hot">{t("t.project.delay", { n: data.delay_days })}</span>}
        <span>
          <span className="mr-1 inline-block h-2 w-4 rounded bg-hot align-middle" /> {t("t.project.critical")}
        </span>
        <span>
          <span className="mr-1 inline-block h-1 w-4 rounded bg-text-mute align-middle" /> {t("t.gantt.baseline")}
        </span>
      </div>
      <div className="overflow-x-auto rounded-xl border border-line" ref={area}>
        <div style={{ width: 220 + days.length * DAY_W }} onPointerMove={move} onPointerUp={up}>
          <div className="sticky top-0 flex border-b border-line bg-ink-900/80 text-[10px] text-text-mute">
            <div className="w-[220px] shrink-0" />
            {days.map((d) => (
              <div key={d} className={`shrink-0 border-l border-line/40 text-center ${d === today ? "bg-accent/20 text-text" : ""}`} style={{ width: DAY_W }}>
                {Number(d.slice(8)) === 1 || d === days[0] ? dayLabel(d, lang, { month: "short" }) : ""}
                <div className="tabular-nums">{Number(d.slice(8))}</div>
              </div>
            ))}
          </div>
          {data.items.map((item) => {
            const shift = drag?.id === item.id ? drag.delta : 0;
            const left = x(addDays(item.start, shift));
            const width = Math.max(item.milestone ? 14 : DAY_W - 4, (diffDays(item.end, item.start) + 1) * DAY_W - 4);
            const color = item.completed ? "#22c55e" : item.critical ? "#ef4444" : item.late ? "#f59e0b" : "#3b82f6";
            return (
              <div key={item.id} className="relative flex h-9 items-center border-b border-line/30">
                <button type="button" className={`w-[220px] shrink-0 truncate px-2 text-left text-[12.5px] hover:underline ${item.completed ? "text-text-dim line-through" : ""}`} onClick={() => onOpen(item.id)}>
                  {item.milestone ? "◆ " : ""}
                  {item.title}
                </button>
                <div className="relative h-full flex-1">
                  {item.baseline_start && item.baseline_due && (
                    <div className="absolute bottom-1 h-1 rounded bg-text-mute/70" style={{ left: x(item.baseline_start), width: (diffDays(item.baseline_due, item.baseline_start) + 1) * DAY_W - 4 }} />
                  )}
                  <div
                    role="button"
                    tabIndex={0}
                    data-testid="gantt-bar"
                    aria-label={`${item.title}: ${item.start} – ${item.end}${item.critical ? `, ${t("t.project.critical")}` : `, ${t("t.project.slack", { n: item.slack_days })}`}`}
                    title={`${item.start} – ${item.end} · ${item.critical ? t("t.project.critical") : t("t.project.slack", { n: item.slack_days })}${item.estimate_minutes ? ` · ${minutesLabel(item.estimate_minutes)}` : ""}`}
                    onPointerDown={(e) => down(item.id, e)}
                    onKeyDown={(e) => e.key === "Enter" && onOpen(item.id)}
                    className={`absolute top-1.5 h-5 cursor-grab touch-none select-none ${item.milestone ? "rotate-45" : "rounded-md"}`}
                    style={{ left: left + 2, width: item.milestone ? 14 : width, height: item.milestone ? 14 : 20, background: color, color: readableOn(color), opacity: drag?.id === item.id ? 0.8 : 1 }}
                  >
                    {!item.milestone && width > 60 && <span className="block truncate px-1.5 text-[10.5px] leading-5">{item.title}</span>}
                  </div>
                </div>
              </div>
            );
          })}
          {data.due_date && (
            <div className="pointer-events-none relative h-0">
              <div className="absolute -top-full border-l-2 border-dashed border-warm" style={{ left: 220 + x(data.due_date) + DAY_W, height: data.items.length * 36 }} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/** ZAD-57: najbliższe dni z kodami zmian i zadaniami dopasowanymi do typu dnia. */
export function ShiftDaysView({ tasks, today, run, onOpen }: { tasks: Task[]; today: Day; run: Run; onOpen: (task: Task) => void }) {
  const t = useT();
  const lang = useLang();
  const end = addDays(today, 13);
  const rota = useRotaSchedule(today, end).data;
  const plan = usePlan(14).data;
  const open = tasks.filter((x) => !x.completed);
  const undated = open.filter((x) => !x.due && !x.blocked && x.status !== "someday" && x.status !== "waiting");
  const used = new Set<number>(); // każda podpowiedź tylko raz
  return (
    <div className="space-y-2" data-testid="shift-days">
      <h3 className="px-1 text-[13px] font-semibold text-text-dim">{t("t.shift.title")}</h3>
      {Array.from({ length: 14 }, (_, i) => addDays(today, i)).map((day) => {
        const shifts = rota?.days.find((d) => d.date === day)?.shifts.filter((s) => s.kind !== "off") ?? [];
        const info = plan?.days.find((d) => d.day === day);
        const due = open.filter((x) => dueDay(x) === day || (day === today && x.overdue));
        const tired = info?.after_night || info?.heavy;
        const suggestion = undated.find((x) => !used.has(x.id) && (tired ? x.energy === "low" : !shifts.length ? x.energy !== "low" : x.energy !== "high"));
        if (suggestion) used.add(suggestion.id);
        return (
          <div key={day} className={`rounded-xl border p-2 ${day === today ? "border-glow/70" : "border-line"}`} data-day={day}>
            <div className="flex flex-wrap items-center gap-2 text-[12.5px]">
              <span className="w-28 font-semibold capitalize">{dayLabel(day, lang, { weekday: "short", day: "numeric", month: "short" })}</span>
              {shifts.length ? (
                shifts.map((s) => (
                  <span key={`${s.calendar_id}-${s.code}`} className="rounded px-1.5 text-[11px] font-bold" style={{ background: s.color, color: readableOn(s.color) }}>
                    {s.code} {s.name}
                  </span>
                ))
              ) : (
                <span className="text-ok">{t("t.shift.off")}</span>
              )}
              {info?.after_night && (
                <span className="inline-flex items-center gap-1 text-violet">
                  <Moon className="h-3 w-3" /> {t("t.shift.afterNight")}
                </span>
              )}
              {info && <span className="ml-auto text-text-mute">{t("t.shift.free", { h: minutesLabel(Math.min(info.capacity, info.free_minutes)) || "0 min" })}</span>}
            </div>
            {due.map((task) => (
              <TaskRow key={task.id} task={task} today={today} onOpen={onOpen} onToggle={(x) => toggle(run, x)} />
            ))}
            {suggestion && (
              <button type="button" className="mt-1 flex w-full items-center gap-2 rounded-lg border border-dashed border-line px-2 py-1 text-left text-[12px] text-text-dim hover:text-text" onClick={() => run(() => taskApi.update(suggestion.id, { due: day }))}>
                {suggestion.energy === "high" ? <Zap className="h-3 w-3 text-warm" /> : <BatteryLow className="h-3 w-3 text-glow" />}
                {t("t.shift.suggest")}: {suggestion.title}
              </button>
            )}
          </div>
        );
      })}
    </div>
  );
}
