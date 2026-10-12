import { Copy, ExternalLink, History, Pause, Play, Plus, SkipForward, Sun, Star, Timer, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";

import { Choice, ErrorText, Field, Group, Toggle } from "../../components/Form";
import { Modal } from "../../components/Modal";
import { Loading } from "../../components/States";
import type { Day } from "../../lib/days";
import { formatShortDate, formatTime } from "../../lib/format";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import { minutesLabel, projectPath, taskApi, useTaskDetail, useTaskOverview, useTasks, useTaskActions, type Reminder, type Task, type TaskDetail as Detail, type TaskInput } from "../../lib/tasks";
import { buildRepeat, parseRepeat, RecurrenceEditor, type Repeat } from "../calendar/RecurrenceEditor";
import { CheckCircle } from "./TaskRow";

const REMINDERS = [0, 15, 30, 60, 120, 1440, 2880];

type Form = TaskInput & { id: number; repeat: Repeat; dueDate: string; dueTime: string; labelText: string };

function toForm(d: Detail, today: Day): Form {
  const start = d.due?.slice(0, 10) ?? today;
  return {
    ...d,
    repeat: parseRepeat(d.rrule, d.shift_rule, start),
    dueDate: d.due?.slice(0, 10) ?? "",
    dueTime: d.due && d.due.length > 10 ? d.due.slice(11, 16) : "",
    labelText: d.labels.join(", "),
  };
}

const INPUT_KEYS: (keyof TaskInput)[] = [
  "project_id", "section_id", "parent_id", "title", "notes", "checklist", "labels", "priority", "status", "due", "deadline", "start_date",
  "estimate_minutes", "energy", "location", "color", "links", "urgent", "important", "waiting_for", "rrule", "repeat_from", "shift_rule",
  "reminders", "custom", "my_day", "top3", "milestone", "private",
];

function fromForm(f: Form): Partial<TaskInput> {
  const { repeat, dueDate, dueTime, labelText } = f;
  const rest = Object.fromEntries(INPUT_KEYS.map((k) => [k, f[k]])) as unknown as TaskInput;
  const due = dueDate ? (dueTime ? `${dueDate}T${dueTime}:00` : dueDate) : null;
  const rep = buildRepeat(repeat, dueDate || new Date().toISOString().slice(0, 10), !dueTime);
  const labels = labelText
    .split(",")
    .map((x) => x.trim().replace(/^[@#]/, ""))
    .filter(Boolean);
  const out: Partial<TaskInput> = { ...rest, due, labels, rrule: rep.rrule, shift_rule: rep.shift_rule };
  out.links = (rest.links ?? []).filter((l) => l.url.trim());
  out.checklist = (rest.checklist ?? []).filter((c) => c.text.trim());
  return out;
}

function reminderLabel(r: Reminder, t: (k: TranslationKey, v?: Record<string, string | number>) => string): string {
  if (r.at) return r.at.replace("T", " ").slice(0, 16);
  const m = r.minutes ?? 0;
  if (m === 0) return t("cal.reminder.atStart");
  if (m % 1440 === 0) return t("cal.reminder.days", { n: m / 1440 });
  if (m % 60 === 0) return t("cal.reminder.hours", { n: m / 60 });
  return t("cal.reminder.minutes", { n: m });
}

export function TaskDetail({ id, tz, onClose, onOpen }: { id: number; tz: string; onClose: () => void; onOpen: (id: number) => void }) {
  const t = useT();
  const lang = useLang();
  const detail = useTaskDetail(id);
  const overview = useTaskOverview().data;
  const actions = useTaskActions();
  const today = overview?.today ?? new Date().toISOString().slice(0, 10);
  // Formularz ładuje się raz na zadanie: szybkie akcje (Mój dzień, podzadania, timer) odświeżają dane z serwera,
  // ale nie mogą skasować tego, co właśnie wpisujesz. Zapis wysyła tylko pola zmienione względem stanu z otwarcia.
  const [initial, setInitial] = useState<Form | null>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [subtask, setSubtask] = useState("");
  const [comment, setComment] = useState("");
  const [more, setMore] = useState(false);
  useEffect(() => {
    if (detail.data && initial?.id !== detail.data.id) {
      const loaded = toForm(detail.data, today);
      setInitial(loaded);
      setForm(loaded);
    }
  }, [detail.data, today]);

  if (!form || !detail.data || !overview) {
    return (
      <Modal title={t("t.title")} onClose={onClose} wide>
        <Loading />
      </Modal>
    );
  }
  const d = detail.data;
  const set = <K extends keyof Form>(key: K, value: Form[K]) => setForm({ ...form, [key]: value });
  const project = overview.projects.find((p) => p.id === form.project_id);
  const statuses = project?.statuses ?? overview.statuses;
  const sections = overview.sections.filter((s) => s.project_id === form.project_id);
  const running = overview.timer?.task_id === d.id;

  function changes(): Partial<TaskInput> {
    const now = fromForm(form!);
    const before = fromForm(initial!);
    const out: Record<string, unknown> = {};
    for (const key of Object.keys(now) as (keyof TaskInput)[]) {
      if (JSON.stringify(now[key]) !== JSON.stringify(before[key])) out[key] = now[key];
    }
    return out as Partial<TaskInput>;
  }

  async function save(close = true) {
    const diff = changes();
    if (Object.keys(diff).length === 0) {
      if (close) onClose();
      return;
    }
    const saved = await actions.run(() => taskApi.update(d.id, diff));
    if (saved && close) onClose();
  }

  const link = (i: number, patch: Partial<{ title: string; url: string }>) => set("links", form.links.map((l, j) => (j === i ? { ...l, ...patch } : l)));

  return (
    <Modal title={project ? projectPath(overview.projects, project.id) : t("t.inbox")} onClose={onClose} wide>
      <form
        className="space-y-4"
        data-testid="task-detail"
        onSubmit={(e) => {
          e.preventDefault();
          void save();
        }}
      >
        <div className="flex items-start gap-3">
          <span className="mt-2">
            <CheckCircle task={d} size={22} onToggle={() => actions.run<unknown>(() => (d.completed ? taskApi.reopen(d.id) : taskApi.complete(d.id)))} />
          </span>
          <input className="input text-[17px] font-medium" aria-label={t("t.field.title")} value={form.title} maxLength={500} onChange={(e) => set("title", e.target.value)} />
          <button type="button" className={`icon-btn ${d.my_day === today ? "text-warm" : ""}`} title={t("t.myDay")} aria-label={t("t.myDay")} aria-pressed={d.my_day === today} onClick={() => actions.run(() => taskApi.myDay(d.id, d.my_day !== today))}>
            <Sun className="h-4 w-4" />
          </button>
          <button type="button" className={`icon-btn ${d.top3 === today ? "text-warm" : ""}`} title={t("t.top3")} aria-label={t("t.top3")} aria-pressed={d.top3 === today} onClick={() => actions.run(() => taskApi.top3(d.id, d.top3 !== today))}>
            <Star className="h-4 w-4" fill={d.top3 === today ? "currentColor" : "none"} />
          </button>
        </div>
        <textarea className="input min-h-[70px]" placeholder={t("t.field.notes")} aria-label={t("t.field.notes")} value={form.notes} onChange={(e) => set("notes", e.target.value)} />

        <div className="grid gap-3 sm:grid-cols-[1.5fr_1fr_1fr]">
          <Field label={t("t.field.due")}>
            <div className="flex gap-1.5">
              <input className="input min-w-0 flex-1" type="date" aria-label={t("t.field.due")} value={form.dueDate} onChange={(e) => set("dueDate", e.target.value)} />
              <input className="input w-[112px] shrink-0" type="time" aria-label={t("t.field.dueTime")} value={form.dueTime} disabled={!form.dueDate} onChange={(e) => set("dueTime", e.target.value)} />
            </div>
          </Field>
          <Field label={t("t.field.deadline")}>
            <input className="input" type="date" value={form.deadline ?? ""} onChange={(e) => set("deadline", e.target.value || null)} />
          </Field>
          <Field label={t("t.field.start")}>
            <input className="input" type="date" value={form.start_date ?? ""} onChange={(e) => set("start_date", e.target.value || null)} />
          </Field>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <Group label={t("t.field.priority")}>
            <Choice value={String(form.priority) as "1" | "2" | "3" | "4"} onChange={(v) => set("priority", Number(v) as 1 | 2 | 3 | 4)} options={(["1", "2", "3", "4"] as const).map((p) => ({ id: p, label: `P${p}` }))} />
          </Group>
          <Field label={t("t.field.status")}>
            <select className="input" value={form.status} onChange={(e) => set("status", e.target.value)}>
              {statuses.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("t.field.project")}>
            <select className="input" value={form.project_id ?? ""} onChange={(e) => setForm({ ...form, project_id: e.target.value ? Number(e.target.value) : null, section_id: null })}>
              <option value="">{t("t.inbox")}</option>
              {overview.projects
                .filter((p) => p.status !== "archived")
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {projectPath(overview.projects, p.id)}
                  </option>
                ))}
            </select>
          </Field>
          {sections.length > 0 && (
            <Field label={t("t.field.section")}>
              <select className="input" value={form.section_id ?? ""} onChange={(e) => set("section_id", e.target.value ? Number(e.target.value) : null)}>
                <option value="">—</option>
                {sections.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </Field>
          )}
          <Field label={t("t.field.labels")}>
            <input className="input" list="task-labels" value={form.labelText} onChange={(e) => set("labelText", e.target.value)} placeholder="telefon, dom" />
            <datalist id="task-labels">
              {overview.labels.map((l) => (
                <option key={l.name} value={l.name} />
              ))}
            </datalist>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label={t("t.field.estimate")}>
              <input className="input" type="number" min={0} max={10000} value={form.estimate_minutes ?? ""} onChange={(e) => set("estimate_minutes", e.target.value ? Number(e.target.value) : null)} />
            </Field>
            <Group label={t("t.field.energy")}>
              <select className="input" aria-label={t("t.field.energy")} value={form.energy ?? ""} onChange={(e) => set("energy", (e.target.value || null) as Form["energy"])}>
                <option value="">{t("t.energy.none")}</option>
                <option value="high">{t("t.energy.high")}</option>
                <option value="low">{t("t.energy.low")}</option>
              </select>
            </Group>
          </div>
        </div>
        {form.status === "waiting" && (
          <Field label={t("t.field.waiting")}>
            <input className="input" value={form.waiting_for} onChange={(e) => set("waiting_for", e.target.value)} />
          </Field>
        )}

        <Group label={t("t.checklist")}>
          <div className="space-y-1">
            {form.checklist.map((item, i) => (
              <div key={i} className="flex items-center gap-2">
                <input type="checkbox" className="h-4 w-4" checked={item.done} onChange={(e) => set("checklist", form.checklist.map((c, j) => (j === i ? { ...c, done: e.target.checked } : c)))} aria-label={item.text} />
                <input className="input py-1" value={item.text} onChange={(e) => set("checklist", form.checklist.map((c, j) => (j === i ? { ...c, text: e.target.value } : c)))} />
                <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => set("checklist", form.checklist.filter((_, j) => j !== i))}>
                  <X className="h-4 w-4" />
                </button>
              </div>
            ))}
            <button type="button" className="text-[12.5px] text-glow hover:underline" onClick={() => set("checklist", [...form.checklist, { text: "", done: false }])}>
              + {t("t.addItem")}
            </button>
          </div>
        </Group>

        <Group label={t("t.subtasks")}>
          <div className="space-y-1">
            {d.subtasks.map((s) => (
              <div key={s.id} className="flex items-center gap-2 text-[13.5px]">
                <CheckCircle task={s} size={18} onToggle={() => actions.run<unknown>(() => (s.completed ? taskApi.reopen(s.id) : taskApi.complete(s.id)))} />
                <button type="button" className={`flex-1 truncate text-left hover:underline ${s.completed ? "text-text-dim line-through" : ""}`} onClick={() => onOpen(s.id)}>
                  {s.title}
                </button>
              </div>
            ))}
            <div className="flex gap-2">
              <input
                className="input py-1"
                placeholder={t("t.addSubtask")}
                aria-label={t("t.addSubtask")}
                value={subtask}
                onChange={(e) => setSubtask(e.target.value)}
                onKeyDown={async (e) => {
                  if (e.key === "Enter" && subtask.trim()) {
                    e.preventDefault();
                    if (await actions.run(() => taskApi.create({ title: subtask.trim(), parent_id: d.id }))) setSubtask("");
                  }
                }}
              />
            </div>
          </div>
        </Group>

        <RecurrenceEditor value={form.repeat} onChange={(repeat) => set("repeat", repeat)} start={form.dueDate || today} shiftOptions={["off", "codes", "after", "before", "first"]} />
        {form.repeat.mode !== "none" && (
          <div className="flex flex-wrap items-center gap-3 text-[12.5px]">
            <span className="text-text-dim">{t("t.repeatFrom")}</span>
            <Choice value={form.repeat_from} onChange={(v) => set("repeat_from", v)} options={[{ id: "due", label: t("t.repeatFrom.due") }, { id: "done", label: t("t.repeatFrom.done") }]} />
            {d.recurring && (
              <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" onClick={() => actions.run(() => taskApi.skip(d.id))}>
                <SkipForward className="h-4 w-4" /> {t("t.skip")}
              </button>
            )}
          </div>
        )}

        <Group label={t("t.field.reminders")}>
          <div className="flex flex-wrap items-center gap-1.5">
            {form.reminders.map((r, i) => (
              <span key={i} className="chip gap-1 border-line text-text normal-case">
                {reminderLabel(r, t)}
                <button type="button" aria-label={t("common.remove")} onClick={() => set("reminders", form.reminders.filter((_, j) => j !== i))}>
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
            <select className="input w-auto py-1" aria-label={t("cal.addReminder")} value="" disabled={!form.dueDate} onChange={(e) => e.target.value && set("reminders", [...form.reminders, { minutes: Number(e.target.value) }])}>
              <option value="">+ {t("cal.addReminder")}</option>
              {REMINDERS.filter((m) => !form.reminders.some((r) => r.minutes === m)).map((m) => (
                <option key={m} value={m}>
                  {reminderLabel({ minutes: m }, t)}
                </option>
              ))}
            </select>
          </div>
        </Group>

        <button type="button" className="text-[12.5px] text-glow hover:underline" aria-expanded={more} onClick={() => setMore(!more)}>
          {more ? t("cal.less") : t("cal.more_options")}
        </button>
        {more && (
          <div className="space-y-4 rounded-xl border border-line p-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <Group label={`${t("t.field.matrix")}: ${t("t.urgent")}`}>
                <Choice value={form.urgent === null ? "auto" : form.urgent ? "yes" : "no"} onChange={(v) => set("urgent", v === "auto" ? null : v === "yes")} options={[{ id: "auto", label: t("t.auto") }, { id: "yes", label: t("t.urgent") }, { id: "no", label: t("t.notUrgent") }]} />
              </Group>
              <Group label={`${t("t.field.matrix")}: ${t("t.important")}`}>
                <Choice value={form.important === null ? "auto" : form.important ? "yes" : "no"} onChange={(v) => set("important", v === "auto" ? null : v === "yes")} options={[{ id: "auto", label: t("t.auto") }, { id: "yes", label: t("t.important") }, { id: "no", label: t("t.notImportant") }]} />
              </Group>
              <Field label={t("t.field.location")}>
                <input className="input" value={form.location} onChange={(e) => set("location", e.target.value)} />
              </Field>
              <Field label={t("t.field.color")}>
                <div className="flex items-center gap-2">
                  <input className="input h-[38px] w-16 p-1" type="color" value={form.color ?? "#e2e8f0"} onChange={(e) => set("color", e.target.value)} />
                  {form.color && (
                    <button type="button" className="text-[12px] text-text-dim" onClick={() => set("color", null)}>
                      {t("cal.colorDefault")}
                    </button>
                  )}
                </div>
              </Field>
            </div>
            <div className="flex flex-wrap gap-4">
              <Toggle label={t("t.field.milestone")} checked={form.milestone} onChange={(v) => set("milestone", v)} />
              <Toggle label={t("t.field.private")} checked={form.private} onChange={(v) => set("private", v)} />
            </div>
            {project && project.fields.length > 0 && (
              <Group label={t("t.field.custom")}>
                <div className="grid gap-2 sm:grid-cols-2">
                  {project.fields.map((f) => (
                    <Field key={f.id} label={f.name}>
                      {f.type === "select" ? (
                        <select className="input" value={String(form.custom[f.id] ?? "")} onChange={(e) => set("custom", { ...form.custom, [f.id]: e.target.value || null })}>
                          <option value="">—</option>
                          {f.options.map((o) => (
                            <option key={o} value={o}>
                              {o}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <input
                          className="input"
                          type={f.type === "number" || f.type === "money" ? "number" : f.type === "date" ? "date" : "text"}
                          value={String(form.custom[f.id] ?? "")}
                          onChange={(e) => set("custom", { ...form.custom, [f.id]: e.target.value || null })}
                        />
                      )}
                    </Field>
                  ))}
                </div>
              </Group>
            )}
            <Group label={t("t.field.links")}>
              <div className="space-y-1.5">
                {form.links.map((l, i) => (
                  <div key={i} className="flex flex-wrap items-center gap-1.5">
                    <input className="input w-36" placeholder={t("cal.linkTitle")} value={l.title} onChange={(e) => link(i, { title: e.target.value })} />
                    <input className="input min-w-0 flex-1" placeholder="https://…" value={l.url} onChange={(e) => link(i, { url: e.target.value })} />
                    {/^https?:\/\//.test(l.url) && (
                      <a className="icon-btn" href={l.url} target="_blank" rel="noreferrer noopener" aria-label={t("cal.openLink")}>
                        <ExternalLink className="h-4 w-4" />
                      </a>
                    )}
                    <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => set("links", form.links.filter((_, j) => j !== i))}>
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
                <button type="button" className="text-[12.5px] text-glow hover:underline" onClick={() => set("links", [...form.links, { title: "", url: "" }])}>
                  + {t("cal.addLink")}
                </button>
              </div>
            </Group>
            <Dependencies detail={d} onOpen={onOpen} run={actions.run} />
          </div>
        )}

        <Group label={t("t.time")}>
          <div className="flex flex-wrap items-center gap-2 text-[13px]">
            <span className="text-text-dim">
              {t("t.field.spent")}: {minutesLabel(d.spent_minutes) || "0 min"}
              {d.estimate_minutes ? ` / ${minutesLabel(d.estimate_minutes)}` : ""}
            </span>
            {running ? (
              <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" onClick={() => actions.run(() => taskApi.stopTimer())}>
                <Pause className="h-4 w-4" /> {t("t.stopTimer")}
              </button>
            ) : (
              <>
                <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" onClick={() => actions.run(() => taskApi.startTimer(d.id))}>
                  <Play className="h-4 w-4" /> {t("t.startTimer")}
                </button>
                <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" onClick={() => actions.run(() => taskApi.startTimer(d.id, "pomodoro"))}>
                  <Timer className="h-4 w-4" /> {t("t.pomodoro")}
                </button>
              </>
            )}
            <select className="input w-auto py-1" aria-label={t("t.addMinutes")} value="" onChange={(e) => e.target.value && actions.run(() => taskApi.addTime(d.id, Number(e.target.value)))}>
              <option value="">+ {t("t.addMinutes")}</option>
              {[15, 30, 45, 60, 90, 120].map((m) => (
                <option key={m} value={m}>
                  {minutesLabel(m)}
                </option>
              ))}
            </select>
          </div>
        </Group>

        <Group label={t("t.comments")}>
          <div className="space-y-1.5">
            {d.comments.map((c) => (
              <div key={c.id} className="group flex gap-2 rounded-lg bg-white/[0.03] px-2.5 py-1.5 text-[13px]">
                <div className="flex-1 whitespace-pre-wrap">{c.text}</div>
                <span className="shrink-0 text-[11px] text-text-mute">{formatShortDate(c.created_at, tz, lang)}</span>
                <button type="button" className="opacity-0 group-hover:opacity-100" aria-label={t("common.remove")} onClick={() => actions.run(() => taskApi.removeComment(c.id))}>
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
            <div className="flex gap-2">
              <input className="input py-1" placeholder={t("t.addComment")} aria-label={t("t.addComment")} value={comment} onChange={(e) => setComment(e.target.value)} />
              <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" disabled={!comment.trim()} onClick={async () => (await actions.run(() => taskApi.comment(d.id, comment.trim()))) !== undefined && setComment("")}>
                <Plus className="h-4 w-4" />
              </button>
            </div>
          </div>
        </Group>

        {d.history.length > 0 && (
          <details className="text-[12px] text-text-dim">
            <summary className="flex cursor-pointer items-center gap-1.5">
              <History className="h-3.5 w-3.5" /> {t("t.history")}
            </summary>
            <ul className="mt-1.5 space-y-0.5">
              {d.history.map((h, i) => (
                <li key={i} className={h.undone ? "line-through" : ""}>
                  {formatShortDate(h.at, tz, lang)} {formatTime(h.at, tz, lang)} · {h.summary}
                  {h.fields.length ? ` (${h.fields.join(", ")})` : ""}
                </li>
              ))}
            </ul>
          </details>
        )}

        <ErrorText>{actions.error}</ErrorText>
        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
          <button type="submit" className="btn-primary" disabled={actions.pending || !form.title.trim()}>
            {t("common.save")}
          </button>
          <button type="button" className="btn-ghost" onClick={onClose}>
            {t("common.cancel")}
          </button>
          <button
            type="button"
            className="btn-ghost"
            onClick={async () => {
              const copy = await actions.run(() => taskApi.create({ ...fromForm(form), my_day: null, top3: null }));
              if (copy) onOpen(copy.id);
            }}
          >
            <Copy className="h-4 w-4" /> {t("t.duplicate")}
          </button>
          {!d.completed && (
            <button type="button" className="btn-ghost" onClick={() => actions.run(() => taskApi.cancel(d.id))}>
              {t("t.cancelTask")}
            </button>
          )}
          <button
            type="button"
            className="btn-ghost ml-auto text-hot"
            onClick={async () => {
              if (window.confirm(t("t.deleteConfirm", { title: d.title })) && (await actions.run(() => taskApi.remove(d.id))) !== undefined) onClose();
            }}
          >
            <Trash2 className="h-4 w-4" /> {t("t.delete")}
          </button>
        </div>
      </form>
    </Modal>
  );
}

function Dependencies({ detail, onOpen, run }: { detail: Detail; onOpen: (id: number) => void; run: <R>(fn: () => Promise<R>) => Promise<R | undefined> }) {
  const t = useT();
  const all = useTasks({ view: "all" }).data?.tasks ?? [];
  const [target, setTarget] = useState("");
  const [kind, setKind] = useState<"FS" | "SS" | "FF">("FS");
  const [lag, setLag] = useState(0);
  const candidates = all.filter((x: Task) => x.id !== detail.id && !detail.dependencies.some((d) => d.depends_on_id === x.id));
  return (
    <Group label={t("t.dependencies")}>
      <div className="space-y-1 text-[13px]">
        {detail.dependencies.map((dep) => (
          <div key={dep.id} className="flex items-center gap-2">
            <span className="text-text-dim">{dep.direction === "before" ? t("t.dependsOn") : t("t.blocks")}:</span>
            <button type="button" className={`truncate hover:underline ${dep.done && dep.direction === "before" ? "line-through" : ""}`} onClick={() => onOpen(dep.direction === "before" ? dep.depends_on_id : dep.task_id)}>
              {dep.title}
            </button>
            <span className="text-[11.5px] text-text-mute">
              {t(`t.depKind.${dep.kind}` as TranslationKey)}
              {dep.lag_days ? ` +${dep.lag_days}` : ""}
            </span>
            <button type="button" className="icon-btn ml-auto h-7 w-7" aria-label={t("common.remove")} onClick={() => run(() => taskApi.removeDependency(dep.id))}>
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
        <div className="flex flex-wrap items-center gap-1.5">
          <select className="input w-auto max-w-[260px] py-1" aria-label={t("t.addDependency")} value={target} onChange={(e) => setTarget(e.target.value)}>
            <option value="">{t("t.dependsOn")}…</option>
            {candidates.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title}
              </option>
            ))}
          </select>
          <select className="input w-auto py-1" value={kind} onChange={(e) => setKind(e.target.value as "FS" | "SS" | "FF")} aria-label={t("t.dependencies")}>
            {(["FS", "SS", "FF"] as const).map((k) => (
              <option key={k} value={k}>
                {t(`t.depKind.${k}`)}
              </option>
            ))}
          </select>
          <input className="input w-20 py-1" type="number" value={lag} aria-label={t("t.lag")} title={t("t.lag")} onChange={(e) => setLag(Number(e.target.value) || 0)} />
          <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" disabled={!target} onClick={async () => (await run(() => taskApi.addDependency(detail.id, Number(target), kind, lag))) !== undefined && setTarget("")}>
            <Plus className="h-4 w-4" /> {t("t.addDependency")}
          </button>
        </div>
      </div>
    </Group>
  );
}
