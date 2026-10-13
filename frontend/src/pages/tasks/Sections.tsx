import { Check, Plus, Search, Trash2, TriangleAlert, X } from "lucide-react";
import { useState } from "react";

import { Choice, ErrorText, Field, Group } from "../../components/Form";
import { Loading } from "../../components/States";
import { dayLabel } from "../../lib/days";
import { formatTime } from "../../lib/format";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import {
  minutesLabel,
  taskApi,
  useGoals,
  useHabits,
  usePlan,
  useProjectReport,
  useReview,
  useTaskActions,
  useTaskStats,
  type Goal,
  type Habit,
  type KeyResult,
  type PlanProposal,
} from "../../lib/tasks";
import { PeriodReport } from "./PeriodReport";

// --- przegląd tygodnia ------------------------------------------------------------------------------

export function ReviewSection({ onOpen, tz }: { onOpen: (id: number) => void; tz: string }) {
  const t = useT();
  const review = useReview();
  const [done, setDone] = useState<Set<string>>(new Set());
  if (review.isPending || !review.data) return <Loading />;
  return (
    <div className="space-y-3" data-testid="weekly-review">
      <PeriodReport tz={tz} onOpen={onOpen} />
      <p className="text-[13px] text-text-dim">{t("t.review.intro", { n: review.data.completed_last_week })}</p>
      {review.data.steps.map((step) => (
        <section key={step.id} className={`glass p-3 ${done.has(step.id) ? "opacity-60" : ""}`}>
          <div className="mb-1.5 flex items-center gap-2">
            <h2 className="flex-1 text-[14px] font-semibold">{t(`t.review.${step.id}` as TranslationKey)}</h2>
            <button type="button" className={`btn-ghost px-2.5 py-1 text-[12px] ${done.has(step.id) ? "text-ok" : ""}`} onClick={() => setDone(new Set(done).add(step.id))}>
              <Check className="h-3.5 w-3.5" /> {t("t.review.done")}
            </button>
          </div>
          {step.items.length === 0 && <p className="text-[12.5px] text-text-mute">{t("t.review.empty")}</p>}
          <ul className="space-y-0.5">
            {step.items.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  className="flex w-full items-center gap-2 rounded px-1.5 py-1 text-left text-[13px] hover:bg-white/5"
                  onClick={() => (step.id === "stalled_projects" || step.id === "goals" ? undefined : onOpen(item.id))}
                >
                  <span className="flex-1 truncate">{item.title}</span>
                  {item.waiting_for && <span className="text-[11.5px] text-text-dim">⏳ {item.waiting_for}</span>}
                  {item.due && <span className="text-[11.5px] text-text-dim">{item.due.replace("T", " ").slice(0, 16)}</span>}
                  {item.progress !== undefined && <span className="text-[11.5px] text-text-dim">{Math.round(item.progress * 100)}%</span>}
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

// --- planer --------------------------------------------------------------------------------------------

export function PlannerSection({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const [days, setDays] = useState(7);
  const plan = usePlan(days);
  const actions = useTaskActions();
  const [skip, setSkip] = useState<Set<string>>(new Set());
  const [result, setResult] = useState<string | null>(null);
  const key = (p: PlanProposal) => `${p.kind}-${p.task_id ?? p.habit_id}-${p.start}`;
  const chosen = (plan.data?.proposals ?? []).filter((p) => !skip.has(key(p)));

  return (
    <div className="space-y-3" data-testid="planner">
      <p className="text-[13px] text-text-dim">{t("t.planner.intro")}</p>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[12.5px] text-text-dim">{t("t.planner.days")}</span>
        <Choice value={String(days)} onChange={(v) => setDays(Number(v))} options={["1", "3", "7", "14"].map((d) => ({ id: d, label: d }))} />
        <button
          type="button"
          className="btn-primary ml-auto px-3 py-1.5 text-[12.5px]"
          disabled={!chosen.length || actions.pending}
          onClick={async () => {
            const applied = await actions.run(() => taskApi.applyPlan(chosen));
            if (applied) {
              setResult(t("t.planner.applied", { n: applied.events.length }));
              plan.refetch();
            }
          }}
        >
          {t("t.planner.apply")} ({chosen.length})
        </button>
      </div>
      {result && <p className="text-[12.5px] text-ok">{result}</p>}
      <ErrorText>{actions.error}</ErrorText>
      {plan.isPending && <Loading />}
      {plan.data && plan.data.warnings.length > 0 && (
        <div className="rounded-xl border border-warm/50 bg-warm/10 p-3 text-[12.5px]" role="status">
          <div className="mb-1 flex items-center gap-1.5 font-semibold text-warm">
            <TriangleAlert className="h-4 w-4" /> {t("t.planner.warnings")}
          </div>
          <ul className="space-y-0.5">
            {plan.data.warnings.map((w, i) => (
              <li key={i}>{w.message}</li>
            ))}
          </ul>
        </div>
      )}
      {plan.data && plan.data.proposals.length === 0 && <p className="text-[13px] text-text-dim">{t("t.planner.none")}</p>}
      {plan.data?.days
        .filter((d) => plan.data!.proposals.some((p) => p.start.slice(0, 10) === d.day))
        .map((d) => (
          <section key={d.day} className="glass p-3">
            <h3 className="mb-1.5 flex flex-wrap items-center gap-2 text-[13px] font-semibold capitalize">
              {dayLabel(d.day, lang, { weekday: "long", day: "numeric", month: "long" })}
              <span className="font-normal text-text-dim normal-case">
                {d.shifts.length ? d.shifts.join(", ") : t("t.shift.off")} · {t("t.planner.capacity", { m: minutesLabel(d.capacity) || "0 min" })}
              </span>
            </h3>
            {plan.data!.proposals
              .filter((p) => p.start.slice(0, 10) === d.day)
              .map((p) => (
                <label key={key(p)} className="flex cursor-pointer items-start gap-2.5 rounded-lg px-1.5 py-1.5 text-[13px] hover:bg-white/5" data-testid="plan-proposal">
                  <input type="checkbox" className="mt-0.5 h-4 w-4" checked={!skip.has(key(p))} onChange={(e) => setSkip((prev) => { const next = new Set(prev); if (e.target.checked) next.delete(key(p)); else next.add(key(p)); return next; })} />
                  <span className="w-[92px] shrink-0 text-text-dim tabular-nums">
                    {formatTime(p.start, tz, lang)}–{formatTime(p.end, tz, lang)}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="font-medium">{p.kind === "habit" ? "↻ " : ""}{p.title}</span>
                    <span className="block text-[11.5px] text-text-mute" title={t("t.planner.why")}>
                      {p.reason}
                    </span>
                  </span>
                </label>
              ))}
          </section>
        ))}
      <SlotFinder tz={tz} />
      <p className="text-[11.5px] text-text-mute">{t("t.planner.settingsHint")}</p>
    </div>
  );
}

function SlotFinder({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const [minutes, setMinutes] = useState(60);
  const actions = useTaskActions();
  const [slots, setSlots] = useState<{ start: string; end: string; quality: string; working_day: boolean }[] | null>(null);
  return (
    <section className="glass space-y-2 p-3">
      <h3 className="card-title">{t("t.planner.slots")}</h3>
      <div className="flex flex-wrap items-end gap-2">
        <Field label={t("t.planner.slotMinutes")}>
          <input className="input w-28" type="number" min={15} max={600} value={minutes} onChange={(e) => setMinutes(Number(e.target.value) || 60)} />
        </Field>
        <button type="button" className="btn-ghost px-3 py-1.5" onClick={async () => setSlots((await actions.run(() => taskApi.slots(minutes))) ?? null)}>
          <Search className="h-4 w-4" /> {t("t.planner.find")}
        </button>
      </div>
      {slots && (
        <ul className="space-y-0.5 text-[13px]">
          {slots.map((s) => (
            <li key={s.start}>
              {dayLabel(s.start.slice(0, 10), lang, { weekday: "short", day: "numeric", month: "short" })} {formatTime(s.start, tz, lang)}–{formatTime(s.end, tz, lang)}
              <span className="text-text-mute"> · {s.working_day ? t("t.shift.work") : t("t.shift.off")}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

// --- nawyki ------------------------------------------------------------------------------------------------

export function HabitsSection() {
  const t = useT();
  const habits = useHabits().data;
  const actions = useTaskActions();
  const [editing, setEditing] = useState<Partial<Habit> | null>(null);
  const today = new Date().toISOString().slice(0, 10);
  if (!habits) return <Loading />;
  return (
    <div className="space-y-3" data-testid="habits">
      <div className="flex justify-end">
        <button type="button" className="btn-primary px-3 py-1.5 text-[12.5px]" onClick={() => setEditing({ name: "", target: 3, period: "week", minutes: 60, when: "any" })}>
          <Plus className="h-4 w-4" /> {t("t.habits.new")}
        </button>
      </div>
      {editing && <HabitForm value={editing} onClose={() => setEditing(null)} />}
      {habits.length === 0 && !editing && <p className="text-[13px] text-text-dim">{t("t.habits.empty")}</p>}
      {habits.map((h) => {
        const doneToday = h.days.at(-1)?.count ?? 0;
        return (
          <section key={h.id} className="glass p-3">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                aria-pressed={doneToday > 0}
                aria-label={`${t("t.habits.check")}: ${h.name}`}
                onClick={() => actions.run(() => taskApi.logHabit(h.id, h.days.at(-1)?.day ?? today, doneToday ? 0 : 1))}
                className="flex h-7 w-7 items-center justify-center rounded-full border-2"
                style={{ borderColor: h.color, background: doneToday ? h.color : "transparent" }}
              >
                {doneToday > 0 && <Check className="h-4 w-4 text-white" strokeWidth={3} />}
              </button>
              <button type="button" className="flex-1 text-left text-[14px] font-medium hover:underline" onClick={() => setEditing(h)}>
                {h.icon} {h.name}
              </button>
              <span className="text-[12px] text-text-dim">
                {t("t.habits.progress", { done: h.done, target: h.target })} · {t("t.habits.streak", { n: h.streak })}
              </span>
            </div>
            <div className="mt-2 grid grid-flow-col grid-rows-7 gap-[3px] overflow-x-auto" aria-hidden>
              {h.days.map((d) => (
                <span key={d.day} title={d.day} className="h-3 w-3 rounded-sm" style={{ background: d.count ? h.color : "rgb(255 255 255 / 0.06)" }} />
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}

function HabitForm({ value, onClose }: { value: Partial<Habit>; onClose: () => void }) {
  const t = useT();
  const actions = useTaskActions();
  const [form, setForm] = useState(value);
  const set = <K extends keyof Habit>(key: K, v: Habit[K]) => setForm({ ...form, [key]: v });
  return (
    <form
      className="glass space-y-3 p-3"
      onSubmit={async (e) => {
        e.preventDefault();
        if (await actions.run(() => taskApi.saveHabit(form, value.id))) onClose();
      }}
    >
      <div className="grid gap-3 sm:grid-cols-[1fr_90px_140px]">
        <Field label={t("t.habits.name")}>
          <input className="input" value={form.name ?? ""} autoFocus onChange={(e) => set("name", e.target.value)} />
        </Field>
        <Field label={t("t.habits.target")}>
          <input className="input" type="number" min={1} max={31} value={form.target ?? 1} onChange={(e) => set("target", Number(e.target.value))} />
        </Field>
        <Field label={t("t.habits.period")}>
          <select className="input" value={form.period} onChange={(e) => set("period", e.target.value as Habit["period"])}>
            {(["day", "week", "month"] as const).map((p) => (
              <option key={p} value={p}>
                {t(`t.habits.period.${p}`)}
              </option>
            ))}
          </select>
        </Field>
        <Field label={t("t.habits.minutes")}>
          <input className="input" type="number" min={0} max={600} value={form.minutes ?? 0} onChange={(e) => set("minutes", Number(e.target.value))} />
        </Field>
        <Field label={t("t.habits.when")}>
          <select className="input" value={form.when} onChange={(e) => set("when", e.target.value as Habit["when"])}>
            {(["any", "off_days", "work_days"] as const).map((w) => (
              <option key={w} value={w}>
                {t(`t.habits.when.${w}`)}
              </option>
            ))}
          </select>
        </Field>
        <Field label={t("t.habits.time")}>
          <input className="input" type="time" value={form.preferred_time ?? ""} onChange={(e) => set("preferred_time", e.target.value)} />
        </Field>
      </div>
      <ErrorText>{actions.error}</ErrorText>
      <div className="flex gap-2">
        <button type="submit" className="btn-primary" disabled={!form.name?.trim()}>
          {t("common.save")}
        </button>
        <button type="button" className="btn-ghost" onClick={onClose}>
          {t("common.cancel")}
        </button>
        {value.id && (
          <button type="button" className="btn-ghost ml-auto text-hot" onClick={async () => window.confirm(t("t.habits.delete", { name: value.name ?? "" })) && (await actions.run(() => taskApi.removeHabit(value.id!))) !== undefined && onClose()}>
            <Trash2 className="h-4 w-4" />
          </button>
        )}
      </div>
    </form>
  );
}

// --- cele ---------------------------------------------------------------------------------------------------

export function GoalsSection() {
  const t = useT();
  const goals = useGoals().data;
  const [editing, setEditing] = useState<Partial<Goal> | null>(null);
  if (!goals) return <Loading />;
  return (
    <div className="space-y-3" data-testid="goals">
      <div className="flex justify-end">
        <button type="button" className="btn-primary px-3 py-1.5 text-[12.5px]" onClick={() => setEditing({ name: "", period: "", key_results: [] })}>
          <Plus className="h-4 w-4" /> {t("t.goals.new")}
        </button>
      </div>
      {editing && <GoalForm value={editing} onClose={() => setEditing(null)} />}
      {goals.length === 0 && !editing && <p className="text-[13px] text-text-dim">{t("t.goals.empty")}</p>}
      {goals.map((g) => (
        <section key={g.id} className="glass space-y-2 p-3">
          <div className="flex items-center gap-2">
            <button type="button" className="flex-1 text-left text-[15px] font-medium hover:underline" onClick={() => setEditing(g)}>
              {g.name}
            </button>
            {g.period && <span className="chip border-line text-text-dim normal-case">{g.period}</span>}
            <span className="text-[13px] font-semibold tabular-nums" style={{ color: g.color }}>
              {Math.round(g.progress * 100)}%
            </span>
          </div>
          <div className="h-2 rounded-full bg-white/5">
            <div className="h-full rounded-full" style={{ width: `${Math.round(g.progress * 100)}%`, background: g.color }} />
          </div>
          {g.key_results.map((kr, i) => (
            <div key={i} className="flex justify-between text-[12.5px] text-text-dim">
              <span>{kr.name}</span>
              <span className="tabular-nums">
                {kr.current} / {kr.target} {kr.unit}
              </span>
            </div>
          ))}
          {g.projects.length > 0 && <p className="text-[12px] text-text-mute">{t("t.goals.projects", { names: g.projects.map((p) => p.name).join(", ") })}</p>}
        </section>
      ))}
    </div>
  );
}

function GoalForm({ value, onClose }: { value: Partial<Goal>; onClose: () => void }) {
  const t = useT();
  const actions = useTaskActions();
  const [form, setForm] = useState(value);
  const krs = form.key_results ?? [];
  const setKr = (i: number, patch: Partial<KeyResult>) => setForm({ ...form, key_results: krs.map((k, j) => (j === i ? { ...k, ...patch } : k)) });
  return (
    <form
      className="glass space-y-3 p-3"
      onSubmit={async (e) => {
        e.preventDefault();
        if (await actions.run(() => taskApi.saveGoal(form, value.id))) onClose();
      }}
    >
      <div className="grid gap-3 sm:grid-cols-[1fr_180px]">
        <Field label={t("t.goals.name")}>
          <input className="input" value={form.name ?? ""} autoFocus onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </Field>
        <Field label={t("t.goals.period")}>
          <input className="input" value={form.period ?? ""} placeholder="2026-Q4" onChange={(e) => setForm({ ...form, period: e.target.value })} />
        </Field>
      </div>
      <Group label={t("t.goals.kr")}>
        <div className="space-y-1.5">
          {krs.map((kr, i) => (
            <div key={i} className="flex flex-wrap items-center gap-1.5">
              <input className="input min-w-0 flex-1 py-1" placeholder={t("t.goals.krName")} value={kr.name} onChange={(e) => setKr(i, { name: e.target.value })} />
              <input className="input w-20 py-1" type="number" aria-label={t("t.goals.current")} title={t("t.goals.current")} value={kr.current} onChange={(e) => setKr(i, { current: Number(e.target.value) })} />
              <span className="text-text-mute">/</span>
              <input className="input w-20 py-1" type="number" aria-label={t("t.goals.target")} title={t("t.goals.target")} value={kr.target} onChange={(e) => setKr(i, { target: Number(e.target.value) })} />
              <input className="input w-20 py-1" placeholder={t("t.goals.unit")} value={kr.unit} onChange={(e) => setKr(i, { unit: e.target.value })} />
              <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => setForm({ ...form, key_results: krs.filter((_, j) => j !== i) })}>
                <X className="h-4 w-4" />
              </button>
            </div>
          ))}
          <button type="button" className="text-[12.5px] text-glow hover:underline" onClick={() => setForm({ ...form, key_results: [...krs, { name: "", target: 10, current: 0, unit: "" }] })}>
            + {t("t.goals.addKr")}
          </button>
        </div>
      </Group>
      <ErrorText>{actions.error}</ErrorText>
      <div className="flex gap-2">
        <button type="submit" className="btn-primary" disabled={!form.name?.trim()}>
          {t("common.save")}
        </button>
        <button type="button" className="btn-ghost" onClick={onClose}>
          {t("common.cancel")}
        </button>
        {value.id && (
          <button type="button" className="btn-ghost ml-auto text-hot" onClick={async () => window.confirm(t("t.goals.delete", { name: value.name ?? "" })) && (await actions.run(() => taskApi.removeGoal(value.id!))) !== undefined && onClose()}>
            <Trash2 className="h-4 w-4" />
          </button>
        )}
      </div>
    </form>
  );
}

// --- statystyki --------------------------------------------------------------------------------------------

export function StatsSection() {
  const t = useT();
  const lang = useLang();
  const [days, setDays] = useState(30);
  const stats = useTaskStats(days).data;
  if (!stats) return <Loading />;
  const max = Math.max(1, ...stats.per_day.map((d) => d.count));
  const ratio = stats.estimate_ratio;
  return (
    <div className="space-y-3" data-testid="task-stats">
      <Choice value={String(days)} onChange={(v) => setDays(Number(v))} options={["7", "30", "90", "365"].map((d) => ({ id: d, label: t("t.stats.days", { n: d }) }))} />
      <div className="grid gap-3 sm:grid-cols-4">
        {[
          [t("t.stats.completed", { days }), stats.completed],
          [t("t.stats.streak"), t("t.stats.days", { n: stats.streak_days })],
          [t("t.stats.open"), stats.open],
          [t("t.stats.overdue"), stats.overdue],
        ].map(([label, value]) => (
          <div key={String(label)} className="glass p-3">
            <div className="text-[12px] text-text-dim">{label}</div>
            <div className="font-display text-[26px] font-light tabular-nums">{value}</div>
          </div>
        ))}
      </div>
      <section className="glass p-3">
        <div className="flex h-32 items-end gap-[2px]">
          {stats.per_day.map((d) => (
            <div key={d.day} className="flex-1 rounded-t bg-accent/70" style={{ height: `${(d.count / max) * 100}%`, minHeight: d.count ? 3 : 0 }} title={`${dayLabel(d.day, lang, { day: "numeric", month: "short" })}: ${d.count}`} />
          ))}
        </div>
      </section>
      {ratio !== null && (
        <p className="text-[13px] text-text-dim">
          {t("t.stats.accuracy")}: {t("t.stats.accuracyValue", { p: Math.abs(Math.round((ratio - 1) * 100)), dir: ratio >= 1 ? t("t.stats.longer") : t("t.stats.shorter") })}
        </p>
      )}
      {stats.time_by_project.length > 0 && (
        <section className="glass p-3">
          <h3 className="card-title mb-2">{t("t.stats.timeByProject")}</h3>
          {stats.time_by_project.map((row) => (
            <div key={String(row.project_id)} className="flex justify-between text-[13px]">
              <span>{row.name}</span>
              <span className="text-text-dim">{minutesLabel(row.minutes)}</span>
            </div>
          ))}
        </section>
      )}
    </div>
  );
}

// --- raport projektu ---------------------------------------------------------------------------------------

export function ProjectReportSection({ projectId }: { projectId: number }) {
  const t = useT();
  const lang = useLang();
  const report = useProjectReport(projectId).data;
  const actions = useTaskActions();
  const [note, setNote] = useState<{ kind: "risk" | "decision"; title: string } | null>(null);
  if (!report) return <Loading />;
  const max = Math.max(1, ...report.burndown.map((w) => w.remaining));
  return (
    <div className="space-y-3" data-testid="project-report">
      <div className="grid gap-3 sm:grid-cols-4">
        <div className="glass p-3">
          <div className="text-[12px] text-text-dim">{t("t.project.progress", { done: report.done, total: report.total })}</div>
          <div className="font-display text-[26px] font-light">{Math.round(report.progress * 100)}%</div>
        </div>
        <div className="glass p-3">
          <div className="text-[12px] text-text-dim">{t("t.project.forecast", { day: "" })}</div>
          <div className="text-[16px]">{dayLabel(report.forecast_end, lang, { day: "numeric", month: "short", year: "numeric" })}</div>
          {report.delay_days > 0 && <div className="text-[12px] text-hot">{t("t.project.delay", { n: report.delay_days })}</div>}
        </div>
        <div className="glass p-3">
          <div className="text-[12px] text-text-dim">{t("t.field.estimate")}</div>
          <div className="text-[16px]">{minutesLabel(report.estimate_minutes) || "—"}</div>
        </div>
        <div className="glass p-3">
          <div className="text-[12px] text-text-dim">{t("t.field.spent")}</div>
          <div className="text-[16px]">{minutesLabel(report.spent_minutes) || "—"}</div>
        </div>
      </div>
      <section className="glass p-3">
        <h3 className="card-title mb-2">{t("t.project.burndown")}</h3>
        <div className="flex h-28 items-end gap-2">
          {report.burndown.map((w) => (
            <div key={w.week_end} className="flex flex-1 flex-col items-center gap-1">
              <div className="w-full rounded-t bg-accent/70" style={{ height: `${(w.remaining / max) * 90}px` }} title={`${w.week_end}: ${w.remaining}`} />
              <span className="text-[10px] text-text-mute">{dayLabel(w.week_end, lang, { day: "numeric", month: "numeric" })}</span>
            </div>
          ))}
        </div>
      </section>
      {report.critical_path.length > 0 && (
        <p className="text-[12.5px]">
          <span className="text-hot">{t("t.project.critical")}:</span> {report.critical_path.join(" → ")}
        </p>
      )}
      {report.milestones.length > 0 && (
        <section className="glass p-3">
          <h3 className="card-title mb-1">{t("t.project.milestones")}</h3>
          {report.milestones.map((m) => (
            <div key={m.id} className={`text-[13px] ${m.done ? "text-text-dim line-through" : ""}`}>
              ◆ {m.title} {m.due ? `· ${m.due.slice(0, 10)}` : ""}
            </div>
          ))}
        </section>
      )}
      {(["risk", "decision"] as const).map((kind) => {
        const items = kind === "risk" ? report.risks : report.decisions;
        return (
          <section key={kind} className="glass space-y-1.5 p-3">
            <h3 className="card-title">{t(kind === "risk" ? "t.project.risks" : "t.project.decisions")}</h3>
            {items.map((n) => (
              <div key={n.id} className="flex items-center gap-2 text-[13px]">
                {n.level && <span className={`chip normal-case ${n.level === "high" ? "border-hot text-hot" : n.level === "medium" ? "border-warm text-warm" : "border-line text-text-dim"}`}>{n.level}</span>}
                <span className={`flex-1 ${n.status === "closed" ? "line-through" : ""}`}>{n.title}</span>
                <span className="text-[11.5px] text-text-mute">{n.day}</span>
                <button type="button" className="icon-btn h-7 w-7" aria-label={t("common.remove")} onClick={() => actions.run(() => taskApi.removeNote(n.id))}>
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
            {note?.kind === kind ? (
              <form
                className="flex gap-2"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (await actions.run(() => taskApi.saveNote(projectId, { kind, title: note.title, level: kind === "risk" ? "medium" : "" }))) setNote(null);
                }}
              >
                <input className="input py-1" autoFocus value={note.title} onChange={(e) => setNote({ kind, title: e.target.value })} />
                <button type="submit" className="btn-ghost px-3 py-1" disabled={!note.title.trim()}>
                  <Plus className="h-4 w-4" />
                </button>
              </form>
            ) : (
              <button type="button" className="text-[12.5px] text-glow hover:underline" onClick={() => setNote({ kind, title: "" })}>
                + {t(kind === "risk" ? "t.project.addRisk" : "t.project.addDecision")}
              </button>
            )}
          </section>
        );
      })}
      <ErrorText>{actions.error}</ErrorText>
    </div>
  );
}
