import { BarChart3, CalendarPlus, ChevronLeft, ChevronRight, Hourglass, Keyboard, Search, Settings2, Sparkles, Tags } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { ErrorText } from "../../components/Form";
import { Modal } from "../../components/Modal";
import { ErrorBox, Loading } from "../../components/States";
import { capitalize, dayKey, formatTime } from "../../lib/format";
import {
  calApi,
  instantFor,
  localString,
  occurrenceKey,
  useCalActions,
  useCalendarsList,
  useCategories,
  useCountdowns,
  useSearch,
  useView,
  zoned,
  type EventInput,
  type Occurrence,
  type QuickPreview,
  type Scope,
  type ViewData,
} from "../../lib/calendar";
import { addDays, addMonths, dayLabel, monthGrid, monthStart, sameMonth, type Day } from "../../lib/days";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import { useUpdateSettings } from "../../lib/queries";
import { taskApi } from "../../lib/tasks";
import type { Settings } from "../../lib/types";
import { useNow } from "../../lib/useNow";
import { useDailyWeather } from "./DayWeather";
import { EventEditor, type EditorTarget } from "./EventEditor";
import { AgendaList, MonthCalendar, YearCalendar } from "./OtherViews";
import { StatsDialog } from "./StatsDialog";
import { TimeGrid, type Draft } from "./TimeGrid";
import { clampDays, step, viewRange, VIEWS, visibleDays, type ViewKind } from "./util";

const VIEW_KEY = "asystent.kalendarz.widok";
const HIDDEN_KEY = "asystent.kalendarz.ukryteKategorie";
const SHORTCUT_VIEWS: Record<string, ViewKind> = { d: "day", x: "3days", w: "week", r: "workweek", m: "month", y: "year", a: "agenda" };

function rememberedHidden(): Set<number> {
  try {
    const value = JSON.parse(localStorage.getItem(HIDDEN_KEY) ?? "[]");
    return new Set(Array.isArray(value) ? value.filter((x) => typeof x === "number") : []);
  } catch {
    return new Set();
  }
}

function rememberedView(fallback: ViewKind): ViewKind {
  try {
    const value = localStorage.getItem(VIEW_KEY) as ViewKind | null;
    return value && VIEWS.includes(value) ? value : fallback;
  } catch {
    return fallback;
  }
}

export function CalendarPage({ settings }: { settings: Settings }) {
  const t = useT();
  const lang = useLang();
  const tz = settings["location.timezone"];
  const startsOn = settings["calendar.week_start"];
  const now = useNow(60_000);
  const today = dayKey(now, tz);
  const narrow = typeof window !== "undefined" && window.matchMedia?.("(max-width: 767px)").matches;
  const [view, setView] = useState<ViewKind>(() => rememberedView(narrow ? "day" : settings["calendar.default_view"]));
  const [params, setParams] = useSearchParams();
  const [anchor, setAnchor] = useState<Day>(() => (/^\d{4}-\d{2}-\d{2}$/.test(params.get("data") ?? "") ? params.get("data")! : today));
  const [target, setTarget] = useState<EditorTarget | null>(null);
  const [scopeAsk, setScopeAsk] = useState<{ resolve: (s: Scope | null) => void; deleting: boolean } | null>(null);
  const [statsOpen, setStatsOpen] = useState(false);
  const [hidden, setHidden] = useState<Set<number>>(rememberedHidden);
  const calendars = useCalendarsList();
  const actions = useCalActions();
  const updateSettings = useUpdateSettings();
  const weather = useDailyWeather();
  const count = clampDays(settings["calendar.days_count"] ?? 3);

  useEffect(() => {
    try {
      localStorage.setItem(VIEW_KEY, view);
    } catch {
      // bez pamięci przeglądarki widok wraca do domyślnego po odświeżeniu
    }
  }, [view]);

  // Skok do daty z adresu (/kalendarz?data=RRRR-MM-DD), np. z palety Ctrl+K.
  useEffect(() => {
    const day = params.get("data");
    if (day && /^\d{4}-\d{2}-\d{2}$/.test(day)) {
      setAnchor(day);
      setParams({}, { replace: true });
    }
  }, [params]);

  useEffect(() => {
    try {
      localStorage.setItem(HIDDEN_KEY, JSON.stringify([...hidden]));
    } catch {
      // filtr wraca do „wszystkie” po odświeżeniu
    }
  }, [hidden]);

  const days = visibleDays(view, anchor, startsOn, count);
  const [from, to] = viewRange(view, anchor, startsOn, count);
  const raw = useView(from, to, calendars.isSuccess);
  // Filtr kategorii działa na widoku (0 = bez kategorii); kolizje liczy serwer dla wszystkich wydarzeń.
  const viewData = useMemo<ViewData | undefined>(
    () => (raw.data && hidden.size ? { ...raw.data, events: raw.data.events.filter((o) => !hidden.has(o.category_id ?? 0)) } : raw.data),
    [raw.data, hidden],
  );
  const data = { data: viewData };

  // Skróty klawiszowe (jak w Google Calendar); nie działają w polach tekstowych i przy otwartym oknie.
  const blocked = Boolean(target || scopeAsk || statsOpen);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (blocked || e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented) return;
      const el = e.target as HTMLElement | null;
      if (el?.closest("input, textarea, select, [contenteditable='true'], [role='dialog']")) return;
      const key = e.key.length === 1 ? e.key.toLowerCase() : e.key;
      if (key === "t") setAnchor(today);
      else if (key === "ArrowLeft" || key === "k") setAnchor((a) => step(view, a, -1, count));
      else if (key === "ArrowRight" || key === "j") setAnchor((a) => step(view, a, 1, count));
      else if (SHORTCUT_VIEWS[key]) setView(SHORTCUT_VIEWS[key]);
      else if (key === "n" || key === "c") setTarget({ kind: "new", draft: { start: `${anchor}T09:00:00`, end: `${anchor}T10:00:00`, all_day: false } });
      else if (key === "/") document.getElementById("cal-search")?.focus();
      else if (key === "s") setStatsOpen(true);
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [blocked, view, anchor, today, count]);

  if (calendars.isPending) return <Loading />;
  if (calendars.isError) return <ErrorBox onRetry={() => calendars.refetch()} />;

  const askScope = (deleting = false) => new Promise<Scope | null>((resolve) => setScopeAsk({ resolve, deleting }));

  async function save(editorTarget: EditorTarget, values: Partial<EventInput>): Promise<boolean> {
    if (editorTarget.kind === "new") return Boolean(await actions.run(() => calApi.createEvent(values)));
    const occ = editorTarget.occ;
    if (Object.keys(values).length === 0) return true;
    let scope: Scope = "all";
    if (occ.recurring) {
      const chosen = await askScope();
      if (!chosen) return false;
      scope = chosen;
    }
    return Boolean(await actions.run(() => calApi.updateEvent(occ.id, values, scope, occ.recurrence_id || undefined)));
  }

  async function remove(occ: Occurrence): Promise<boolean> {
    let scope: Scope = "all";
    if (occ.recurring) {
      const chosen = await askScope(true);
      if (!chosen) return false;
      scope = chosen;
    }
    return Boolean(await actions.run(() => calApi.deleteEvent(occ.id, scope, occ.recurrence_id || undefined)));
  }

  async function move(occ: Occurrence, start: string, end: string) {
    let scope: Scope = "all";
    if (occ.recurring) {
      const chosen = await askScope();
      if (!chosen) return;
      scope = chosen;
    }
    await actions.run(() => calApi.updateEvent(occ.id, { start, end, tz }, scope, occ.recurrence_id || undefined));
  }

  async function moveDays(occ: Occurrence, delta: number) {
    if (occ.all_day) return move(occ, addDays(occ.start.slice(0, 10), delta), addDays(occ.end.slice(0, 10), delta));
    const shiftLocal = (iso: string) => {
      const z = zoned(iso, tz);
      return localString(addDays(z.day, delta), z.minutes);
    };
    return move(occ, shiftLocal(occ.start), shiftLocal(occ.end));
  }

  async function placeTask(taskId: number, day: string, minutes?: number) {
    const task = raw.data?.tasks?.find((item) => item.id === taskId);
    const estimate = task?.estimate_minutes && task.estimate_minutes > 0 ? task.estimate_minutes : 60;
    await actions.run(async () => {
      if (minutes == null) {
        await taskApi.update(taskId, { due: day });
        return;
      }
      await taskApi.update(taskId, { due: localString(day, minutes) });
      if (!task?.block_event_id) {
        await taskApi.applyPlan([
          {
            kind: "task",
            task_id: taskId,
            title: task?.title ?? t("cal.taskOnGrid"),
            start: instantFor(day, minutes, tz).toISOString(),
            end: instantFor(day, Math.min(1440, minutes + estimate), tz).toISOString(),
            minutes: estimate,
            reason: "kalendarz",
          },
        ]);
      }
    });
  }

  const create = (draft: Draft) => setTarget({ kind: "new", draft: { start: draft.start, end: draft.end, all_day: draft.allDay } });
  const open = (occ: Occurrence) => setTarget({ kind: "edit", occ });
  const title =
    view === "year"
      ? anchor.slice(0, 4)
      : view === "month"
        ? capitalize(dayLabel(anchor, lang, { month: "long", year: "numeric" }))
        : days.length === 1
          ? capitalize(dayLabel(days[0], lang, { weekday: "long", day: "numeric", month: "long", year: "numeric" }))
          : `${dayLabel(days[0], lang, { day: "numeric", month: "short" })} – ${dayLabel(days[days.length - 1], lang, { day: "numeric", month: "short", year: "numeric" })}`;

  return (
    <div className="flex h-[calc(100dvh-80px)] min-h-[560px] gap-4 px-4 pb-20 md:px-6 md:pb-4 print:h-auto">
      <aside className="hidden w-[230px] shrink-0 flex-col gap-3 overflow-y-auto xl:flex print:hidden">
        <MiniMonth anchor={anchor} today={today} startsOn={startsOn} onPick={(d) => setAnchor(d)} />
        <CalendarLayers settings={settings} />
        <CategoryFilter hidden={hidden} onChange={setHidden} />
        <Countdowns />
      </aside>

      <section className="flex min-w-0 flex-1 flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2 print:hidden">
          <button type="button" className="btn-ghost px-3 py-1.5 text-[12.5px]" onClick={() => setAnchor(today)}>
            {t("common.today")}
          </button>
          <button type="button" className="icon-btn" aria-label={t("cal.prev")} onClick={() => setAnchor(step(view, anchor, -1, count))}>
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button type="button" className="icon-btn" aria-label={t("cal.next")} onClick={() => setAnchor(step(view, anchor, 1, count))}>
            <ChevronRight className="h-4 w-4" />
          </button>
          <h1 className="min-w-0 truncate font-display text-[20px] font-light tracking-wide" data-testid="calendar-title">
            {title}
          </h1>
          <div className="ml-auto flex flex-wrap items-center gap-2">
            <SearchBox tz={tz} onPick={(day) => setAnchor(day)} />
            <select className="input w-auto py-1.5 text-[12.5px]" aria-label={t("cal.view")} value={view} onChange={(e) => setView(e.target.value as ViewKind)}>
              {VIEWS.map((v) => (
                <option key={v} value={v}>
                  {v === "3days" ? t("cal.view.ndays", { n: count }) : t(`cal.view.${v}` as TranslationKey)}
                </option>
              ))}
            </select>
            {view === "3days" && (
              <input
                className="input w-[64px] py-1.5 text-[12.5px]"
                type="number"
                min={2}
                max={14}
                aria-label={t("cal.daysCount")}
                title={t("cal.daysCount")}
                value={count}
                onChange={(e) => {
                  const n = Number(e.target.value);
                  if (n >= 2 && n <= 14 && n !== count) updateSettings.mutate({ "calendar.days_count": n });
                }}
              />
            )}
            <button type="button" className="btn-primary px-3 py-1.5 text-[12.5px]" onClick={() => create({ start: `${anchor}T09:00:00`, end: `${anchor}T10:00:00`, allDay: false })}>
              <CalendarPlus className="h-4 w-4" /> {t("cal.newEvent")}
            </button>
            <button type="button" className="icon-btn" aria-label={t("cal.stats")} title={`${t("cal.stats")} (S)`} onClick={() => setStatsOpen(true)}>
              <BarChart3 className="h-4 w-4" />
            </button>
            <span className="icon-btn hidden cursor-help md:inline-flex" tabIndex={0} aria-label={`${t("cal.shortcuts")}: ${t("cal.shortcuts.list")}`} title={t("cal.shortcuts.list")}>
              <Keyboard className="h-4 w-4" />
            </span>
            <Link to="/kalendarz/ustawienia" className="icon-btn" aria-label={t("cal.settings")} title={t("cal.settings")}>
              <Settings2 className="h-4 w-4" />
            </Link>
          </div>
        </div>
        <QuickAdd tz={tz} onEdit={(draft) => setTarget({ kind: "new", draft })} onAdded={(day) => setAnchor(day)} />
        <ErrorText>{actions.error}</ErrorText>

        {["day", "3days", "week", "workweek"].includes(view) && (
          <TimeGrid
            days={days}
            data={data.data}
            tz={tz}
            secondTz={settings["calendar.second_timezone"] || undefined}
            today={today}
            now={now}
            weather={weather}
            onCreate={create}
            onOpen={open}
            onMove={move}
            onDayClick={(day) => (setAnchor(day), setView("day"))}
            onDropTask={(taskId, day, minutes) => void placeTask(taskId, day, minutes)}
          />
        )}
        {view === "month" && (
          <MonthCalendar
            month={anchor}
            days={days}
            data={data.data}
            tz={tz}
            today={today}
            weekNumbers={settings["calendar.week_numbers"]}
            weather={weather}
            onOpen={open}
            onCreateDay={(day) => create({ start: `${day}T09:00:00`, end: `${day}T10:00:00`, allDay: false })}
            onDayClick={(day) => (setAnchor(day), setView("day"))}
            onMoveDays={moveDays}
            onDropTask={(task, day) => void actions.run(() => taskApi.update(task.id, { due: task.all_day ? day : `${day}T${task.due.slice(11, 19)}` }))}
          />
        )}
        {view === "year" && <YearCalendar year={anchor.slice(0, 4)} data={data.data} tz={tz} today={today} onMonth={(m) => (setAnchor(m), setView("month"))} />}
        {view === "agenda" && <AgendaList days={days} data={data.data} tz={tz} today={today} onOpen={open} />}
      </section>

      {target && (
        <EventEditor
          key={target.kind === "edit" ? occurrenceKey(target.occ) : `new-${target.draft.start}`}
          target={target}
          tz={tz}
          conflicts={target.kind === "edit" ? data.data?.conflicts[occurrenceKey(target.occ)] : undefined}
          onClose={() => (setTarget(null), actions.setError(null))}
          onSave={save}
          onDelete={remove}
          onDuplicate={(draft) => setTarget({ kind: "new", draft: { ...draft, summary: draft.summary } })}
          error={actions.error}
          pending={actions.pending}
        />
      )}
      {statsOpen && <StatsDialog from={from} to={to} onClose={() => setStatsOpen(false)} />}
      {scopeAsk && (
        <Modal title={scopeAsk.deleting ? t("cal.scope.deleteTitle") : t("cal.scope.title")} onClose={() => (scopeAsk.resolve(null), setScopeAsk(null))}>
          <div className="flex flex-col gap-2" data-testid="scope-dialog">
            {(["this", "following", "all"] as const).map((scope) => (
              <button
                key={scope}
                type="button"
                className="btn-ghost justify-start"
                onClick={() => {
                  scopeAsk.resolve(scope);
                  setScopeAsk(null);
                }}
              >
                {t(`cal.scope.${scope}`)}
              </button>
            ))}
          </div>
        </Modal>
      )}
    </div>
  );
}

function MiniMonth({ anchor, today, startsOn, onPick }: { anchor: Day; today: Day; startsOn: "monday" | "sunday"; onPick: (d: Day) => void }) {
  const lang = useLang();
  const t = useT();
  const [month, setMonth] = useState(monthStart(anchor));
  useEffect(() => setMonth(monthStart(anchor)), [anchor.slice(0, 7)]);
  const grid = startsOn === "monday" ? monthGrid(month) : monthGrid(month).map((d) => addDays(d, -1));
  return (
    <div className="glass p-3">
      <div className="mb-2 flex items-center gap-1">
        <span className="flex-1 text-[13px] font-semibold capitalize">{dayLabel(month, lang, { month: "long", year: "numeric" })}</span>
        <button type="button" className="icon-btn h-7 w-7" aria-label={t("cal.prev")} onClick={() => setMonth(addMonths(month, -1))}>
          <ChevronLeft className="h-3.5 w-3.5" />
        </button>
        <button type="button" className="icon-btn h-7 w-7" aria-label={t("cal.next")} onClick={() => setMonth(addMonths(month, 1))}>
          <ChevronRight className="h-3.5 w-3.5" />
        </button>
      </div>
      <div className="grid grid-cols-7 gap-0.5 text-center text-[11px]">
        {grid.slice(0, 7).map((d) => (
          <span key={d} className="text-text-mute">
            {dayLabel(d, lang, { weekday: "narrow" })}
          </span>
        ))}
        {grid.map((d) => (
          <button
            key={d}
            type="button"
            onClick={() => onPick(d)}
            className={`rounded py-0.5 tabular-nums ${d === today ? "bg-accent font-semibold text-white" : d === anchor ? "ring-1 ring-glow" : ""} ${sameMonth(d, month) ? "" : "text-text-mute"} hover:bg-white/10`}
          >
            {Number(d.slice(8))}
          </button>
        ))}
      </div>
    </div>
  );
}

function CalendarLayers({ settings }: { settings: Settings }) {
  const t = useT();
  const calendars = useCalendarsList().data ?? [];
  const actions = useCalActions();
  const update = useUpdateSettings();
  return (
    <div className="glass space-y-2 p-3">
      <h2 className="card-title">{t("cal.calendars")}</h2>
      {calendars.map((c) => (
        <label key={c.id} className="flex cursor-pointer items-center gap-2 text-[13px]">
          <input type="checkbox" className="h-4 w-4" style={{ accentColor: c.color }} checked={c.visible} onChange={(e) => actions.run(() => calApi.patchCalendar(c.id, { visible: e.target.checked }))} />
          <span className="truncate">{c.group_name ? `${c.group_name} · ${c.name}` : c.name}</span>
        </label>
      ))}
      <div className="border-t border-line pt-2">
        <label className="flex cursor-pointer items-center gap-2 text-[13px]">
          <input type="checkbox" className="h-4 w-4" checked={settings["calendar.show_shifts"]} onChange={(e) => update.mutate({ "calendar.show_shifts": e.target.checked })} />
          {t("cal.layer.shifts")}
        </label>
        <label className="flex cursor-pointer items-center gap-2 text-[13px]">
          <input
            type="checkbox"
            className="h-4 w-4"
            checked={settings["calendar.holidays"].length > 0}
            onChange={(e) => update.mutate({ "calendar.holidays": e.target.checked ? ["england-and-wales"] : [] })}
          />
          {t("cal.layer.holidays")}
        </label>
      </div>
    </div>
  );
}

function CategoryFilter({ hidden, onChange }: { hidden: Set<number>; onChange: (next: Set<number>) => void }) {
  const t = useT();
  const categories = useCategories().data ?? [];
  if (!categories.length) return null;
  const toggle = (id: number, show: boolean) => {
    const next = new Set(hidden);
    if (show) next.delete(id);
    else next.add(id);
    onChange(next);
  };
  return (
    <div className="glass space-y-2 p-3" data-testid="category-filter">
      <h2 className="card-title flex items-center gap-1.5">
        <Tags className="h-3.5 w-3.5" /> {t("cal.filter")}
      </h2>
      {[...categories, { id: 0, name: t("cal.noCategory"), color: "#64748b", icon: "" }].map((c) => (
        <label key={c.id} className="flex cursor-pointer items-center gap-2 text-[13px]">
          <input type="checkbox" className="h-4 w-4" style={{ accentColor: c.color }} checked={!hidden.has(c.id)} onChange={(e) => toggle(c.id, e.target.checked)} />
          <span className="truncate">
            {c.icon} {c.name}
          </span>
        </label>
      ))}
      {hidden.size > 0 && (
        <button type="button" className="text-[12px] text-glow hover:underline" onClick={() => onChange(new Set())}>
          {t("cal.filter.all")}
        </button>
      )}
    </div>
  );
}

function Countdowns() {
  const t = useT();
  const items = useCountdowns().data ?? [];
  if (!items.length) return null;
  return (
    <div className="glass space-y-1.5 p-3">
      <h2 className="card-title flex items-center gap-1.5">
        <Hourglass className="h-3.5 w-3.5" /> {t("cal.countdowns")}
      </h2>
      {items.map((c) => (
        <div key={c.id} className="flex justify-between gap-2 text-[12.5px]">
          <span className="truncate">{c.summary}</span>
          <span className="shrink-0 text-text-dim">{c.days === 0 ? t("common.today") : t("cal.inDays", { n: c.days })}</span>
        </div>
      ))}
    </div>
  );
}

function QuickAdd({ tz, onEdit, onAdded }: { tz: string; onEdit: (draft: Partial<EventInput>) => void; onAdded: (day: Day) => void }) {
  const t = useT();
  const lang = useLang();
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<QuickPreview | null>(null);
  const actions = useCalActions();

  async function parse() {
    if (!text.trim()) return;
    const result = await actions.run(() => calApi.quick(text));
    if (result) setPreview(result);
  }

  async function add() {
    if (!preview) return;
    const created = await actions.run(() => calApi.createEvent({ ...preview.event, tz }));
    if (created) {
      onAdded(created.start.slice(0, 10));
      setPreview(null);
      setText("");
    }
  }

  const event = preview?.event;
  const when = event
    ? event.all_day
      ? `${dayLabel(event.start!, lang, { weekday: "short", day: "numeric", month: "short" })}${event.end && addDays(event.start!, 1) !== event.end ? ` – ${dayLabel(addDays(event.end, -1), lang, { day: "numeric", month: "short" })}` : ""}`
      : `${dayLabel(event.start!.slice(0, 10), lang, { weekday: "short", day: "numeric", month: "short" })}, ${event.start!.slice(11, 16)}–${event.end!.slice(11, 16)}`
    : "";

  return (
    <div className="print:hidden">
      <form
        className="glass flex items-center gap-2 px-3 py-1.5"
        onSubmit={(e) => {
          e.preventDefault();
          void parse();
        }}
      >
        <Sparkles className="h-4 w-4 shrink-0 text-glow" />
        <input
          className="min-w-0 flex-1 bg-transparent py-1 text-[13.5px] outline-none placeholder:text-text-mute"
          placeholder={t("cal.quick.placeholder")}
          aria-label={t("cal.quick.label")}
          value={text}
          onChange={(e) => (setText(e.target.value), setPreview(null))}
        />
        <button type="submit" className="btn-ghost px-3 py-1 text-[12.5px]" disabled={!text.trim() || actions.pending}>
          {t("cal.quick.check")}
        </button>
      </form>
      {preview && event && (
        <div className="glass mt-2 flex flex-wrap items-center gap-3 p-3 text-[13px]" data-testid="quick-preview">
          <div className="min-w-0 flex-1">
            <div className="font-semibold">{event.summary || t("cal.quick.noTitle")}</div>
            <div className="text-text-dim">
              {when}
              {event.rrule ? ` · ${t("cal.quick.repeats")}` : ""}
              {event.location ? ` · ${event.location}` : ""}
            </div>
            <div className="mt-1 flex flex-wrap gap-1">
              {preview.recognized.map((r, i) => (
                <span key={i} className="chip border-line text-text-dim normal-case">
                  {t(`cal.quick.${r.type}` as TranslationKey)}: {r.text}
                </span>
              ))}
            </div>
          </div>
          <button type="button" className="btn-primary px-3 py-1.5 text-[12.5px]" disabled={!event.summary || actions.pending} onClick={add}>
            {t("common.add")}
          </button>
          <button type="button" className="btn-ghost px-3 py-1.5 text-[12.5px]" onClick={() => (onEdit({ ...event, tz }), setPreview(null))}>
            {t("cal.quick.edit")}
          </button>
        </div>
      )}
      <ErrorText>{actions.error}</ErrorText>
    </div>
  );
}

function SearchBox({ tz, onPick }: { tz: string; onPick: (day: Day) => void }) {
  const t = useT();
  const lang = useLang();
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const hits = useSearch(q).data ?? [];
  useEffect(() => {
    const close = (e: MouseEvent) => box.current && !box.current.contains(e.target as Node) && setOpen(false);
    window.addEventListener("mousedown", close);
    return () => window.removeEventListener("mousedown", close);
  }, []);
  return (
    <div ref={box} className="relative">
      <div className="flex items-center gap-1.5 rounded-lg border border-line bg-ink-850/70 px-2">
        <Search className="h-3.5 w-3.5 text-text-dim" />
        <input
          id="cal-search"
          className="w-36 bg-transparent py-1.5 text-[12.5px] outline-none placeholder:text-text-mute md:w-48"
          placeholder={t("cal.search")}
          aria-label={t("cal.search")}
          value={q}
          onFocus={() => setOpen(true)}
          onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
          onChange={(e) => (setQ(e.target.value), setOpen(true))}
        />
      </div>
      {open && q.trim().length >= 2 && (
        <ul className="glass absolute right-0 z-30 mt-1 max-h-80 w-80 overflow-y-auto p-1" data-testid="search-results">
          {hits.length === 0 && <li className="px-2 py-1.5 text-[12.5px] text-text-dim">{t("cal.search.none")}</li>}
          {hits.map((h) => {
            const when = h.next ?? h.start;
            const day = when.length === 10 ? when : h.next ? dayKey(h.next, tz) : when.slice(0, 10);
            return (
              <li key={h.id}>
                <button
                  type="button"
                  className="w-full rounded px-2 py-1.5 text-left text-[12.5px] hover:bg-white/5"
                  onClick={() => {
                    setOpen(false);
                    onPick(day);
                  }}
                >
                  <div className="truncate font-medium">{h.summary}</div>
                  <div className="truncate text-text-dim">
                    {dayLabel(day, lang, { weekday: "short", day: "numeric", month: "short", year: "numeric" })}
                    {!h.all_day && h.next ? `, ${formatTime(h.next, tz, lang)}` : !h.all_day ? `, ${h.start.slice(11, 16)}` : ""}
                    {h.location ? ` · ${h.location}` : ""}
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

