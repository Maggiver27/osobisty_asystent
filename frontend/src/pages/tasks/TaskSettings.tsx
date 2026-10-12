import { Download, Plus, RotateCcw, Trash2, Undo2, Upload } from "lucide-react";
import { useState } from "react";

import { ErrorText, Field, Section, Toggle } from "../../components/Form";
import { formatShortDate, formatTime } from "../../lib/format";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import { useUpdateSettings } from "../../lib/queries";
import { taskApi, useRules, useTaskActions, useTaskHistory, useTaskOverview, useTaskTrash, useTemplates, type Rule } from "../../lib/tasks";
import type { Settings } from "../../lib/types";

const ACTIONS = ["set_priority", "add_label", "remove_label", "move_to_project", "set_status", "set_due_in_days", "next_free_day", "my_day", "create_task"] as const;

export function TaskSettings({ settings }: { settings: Settings }) {
  const tz = settings["location.timezone"];
  return (
    <div className="space-y-4" data-testid="task-settings">
      <PlannerPrefs settings={settings} />
      <FiltersSection />
      <RulesSection />
      <TemplatesSection />
      <ImportExport />
      <PhoneSection />
      <TrashAndHistory tz={tz} />
    </div>
  );
}

function PlannerPrefs({ settings }: { settings: Settings }) {
  const t = useT();
  const update = useUpdateSettings();
  const [error, setError] = useState<string | null>(null);
  const save = (changes: Partial<Settings>) => update.mutateAsync(changes).then(() => setError(null), (e: Error) => setError(e.message));
  const number = (key: keyof Settings, label: TranslationKey, max: number) => (
    <Field label={t(label)}>
      <input className="input" type="number" min={0} max={max} defaultValue={settings[key] as number} onBlur={(e) => Number(e.target.value) !== settings[key] && save({ [key]: Number(e.target.value) } as Partial<Settings>)} />
    </Field>
  );
  return (
    <Section title={t("t.settings.planner")}>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label={t("t.settings.dayStart")}>
          <input className="input" type="time" defaultValue={settings["planner.day_start"]} onBlur={(e) => e.target.value && save({ "planner.day_start": e.target.value })} />
        </Field>
        <Field label={t("t.settings.dayEnd")}>
          <input className="input" type="time" defaultValue={settings["planner.day_end"]} onBlur={(e) => e.target.value && save({ "planner.day_end": e.target.value })} />
        </Field>
        <Field label={t("t.settings.focus")}>
          <select className="input" value={settings["planner.focus"]} onChange={(e) => save({ "planner.focus": e.target.value as Settings["planner.focus"] })}>
            {(["morning", "afternoon", "evening", "any"] as const).map((f) => (
              <option key={f} value={f}>
                {t(`t.settings.focus.${f}`)}
              </option>
            ))}
          </select>
        </Field>
        {number("planner.max_minutes_workday", "t.settings.workday", 720)}
        {number("planner.max_minutes_offday", "t.settings.offday", 960)}
        {number("planner.commute_minutes", "t.settings.commute", 240)}
        {number("planner.min_block", "t.settings.minBlock", 240)}
        <Field label={t("t.settings.defaultTime")}>
          <input className="input" type="time" defaultValue={settings["tasks.default_time"]} onBlur={(e) => e.target.value && save({ "tasks.default_time": e.target.value })} />
        </Field>
      </div>
      <Toggle label={t("t.settings.taskReminders")} checked={settings["notify.task_reminders"]} onChange={(v) => save({ "notify.task_reminders": v })} />
      <Toggle label={t("t.settings.quiet")} checked={settings["tasks.quiet_on_shift"]} onChange={(v) => save({ "tasks.quiet_on_shift": v })} />
      <ErrorText>{error}</ErrorText>
    </Section>
  );
}

function FiltersSection() {
  const t = useT();
  const filters = useTaskOverview().data?.filters ?? [];
  const actions = useTaskActions();
  const [name, setName] = useState("");
  const [query, setQuery] = useState("");
  return (
    <Section title={t("t.settings.filters")} note={t("t.settings.filterHelp")}>
      {filters.map((f) => (
        <div key={f.id} className="flex flex-wrap items-center gap-2">
          <input className="input w-40 py-1" defaultValue={f.name} aria-label={t("t.settings.filterName")} onBlur={(e) => e.target.value !== f.name && actions.run(() => taskApi.saveFilter({ name: e.target.value, query: f.query }, f.id))} />
          <input className="input min-w-0 flex-1 py-1 font-mono text-[12.5px]" defaultValue={f.query} aria-label={t("t.settings.filterQuery")} onBlur={(e) => e.target.value !== f.query && actions.run(() => taskApi.saveFilter({ name: f.name, query: e.target.value }, f.id))} />
          <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => actions.run(() => taskApi.removeFilter(f.id))}>
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      ))}
      <form
        className="flex flex-wrap gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await actions.run(() => taskApi.saveFilter({ name, query }))) {
            setName("");
            setQuery("");
          }
        }}
      >
        <input className="input w-40" placeholder={t("t.settings.filterName")} aria-label={t("t.settings.filterName")} value={name} onChange={(e) => setName(e.target.value)} />
        <input className="input min-w-0 flex-1 font-mono text-[12.5px]" placeholder="@telefon & !zablokowane" aria-label={t("t.settings.filterQuery")} value={query} onChange={(e) => setQuery(e.target.value)} />
        <button type="submit" className="btn-ghost" disabled={!name.trim() || !query.trim()}>
          <Plus className="h-4 w-4" /> {t("common.add")}
        </button>
      </form>
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}

function RulesSection() {
  const t = useT();
  const rules = useRules().data ?? [];
  const projects = useTaskOverview().data?.projects ?? [];
  const actions = useTaskActions();
  const blank: Partial<Rule> = { name: "", trigger: "created", query: "", actions: [{ type: "set_priority", value: 1 }], enabled: true };
  const [form, setForm] = useState<Partial<Rule>>(blank);
  const action = form.actions?.[0] ?? { type: "set_priority" };
  const setAction = (patch: Record<string, unknown>) => setForm({ ...form, actions: [{ ...action, ...patch }] });
  return (
    <Section title={t("t.settings.rules")} note={t("t.settings.rulesNote")}>
      {rules.map((r) => (
        <div key={r.id} className="flex flex-wrap items-center gap-2 text-[13px]">
          <Toggle label={r.name} checked={r.enabled} onChange={(v) => actions.run(() => taskApi.saveRule({ ...r, enabled: v }, r.id))} />
          <span className="text-text-dim">
            {t(`t.settings.trigger.${r.trigger}`)} · {r.query || "—"} · {r.actions.map((a) => t(`t.settings.action.${a.type}` as TranslationKey)).join(", ")}
          </span>
          <span className="text-[11.5px] text-text-mute">{t("t.settings.runs", { n: r.runs })}</span>
          <button type="button" className="icon-btn ml-auto" aria-label={t("common.remove")} onClick={() => actions.run(() => taskApi.removeRule(r.id))}>
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      ))}
      <form
        className="grid gap-2 rounded-xl border border-line p-3 sm:grid-cols-2"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await actions.run(() => taskApi.saveRule(form))) setForm(blank);
        }}
      >
        <Field label={t("t.settings.ruleName")}>
          <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </Field>
        <Field label={t("t.settings.trigger")}>
          <select className="input" value={form.trigger} onChange={(e) => setForm({ ...form, trigger: e.target.value as Rule["trigger"] })}>
            {(["created", "completed", "daily"] as const).map((x) => (
              <option key={x} value={x}>
                {t(`t.settings.trigger.${x}`)}
              </option>
            ))}
          </select>
        </Field>
        <Field label={t("t.settings.ruleQuery")}>
          <input className="input font-mono text-[12.5px]" value={form.query} placeholder="#Praca & deadline" onChange={(e) => setForm({ ...form, query: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 gap-2">
          <Field label={t("t.settings.action")}>
            <select className="input" value={action.type} onChange={(e) => setAction({ type: e.target.value, value: undefined })}>
              {ACTIONS.map((a) => (
                <option key={a} value={a}>
                  {t(`t.settings.action.${a}`)}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("t.settings.actionValue")}>
            {action.type === "move_to_project" ? (
              <select className="input" value={String((action.value as number | null | undefined) ?? "")} onChange={(e) => setAction({ value: e.target.value ? Number(e.target.value) : null })}>
                <option value="">{t("t.inbox")}</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            ) : action.type === "create_task" ? (
              <input className="input" value={String(action.title ?? "")} onChange={(e) => setAction({ title: e.target.value })} />
            ) : action.type === "next_free_day" || action.type === "my_day" ? (
              <input className="input" disabled value="—" />
            ) : (
              <input className="input" value={String(action.value ?? action.days ?? "")} onChange={(e) => setAction(action.type === "set_due_in_days" ? { days: Number(e.target.value) || 0 } : { value: action.type === "set_priority" ? Number(e.target.value) : e.target.value })} />
            )}
          </Field>
        </div>
        <div className="sm:col-span-2">
          <button type="submit" className="btn-ghost" disabled={!form.name?.trim()}>
            <Plus className="h-4 w-4" /> {t("common.add")}
          </button>
        </div>
      </form>
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}

function TemplatesSection() {
  const t = useT();
  const templates = useTemplates().data ?? [];
  const actions = useTaskActions();
  const [start, setStart] = useState(new Date().toISOString().slice(0, 10));
  return (
    <Section title={t("t.settings.templates")} note={t("t.settings.templatesNote")}>
      <Field label={t("t.settings.templateStart")}>
        <input className="input w-auto" type="date" value={start} onChange={(e) => setStart(e.target.value)} />
      </Field>
      {templates.map((tpl) => (
        <div key={tpl.id} className="flex items-center gap-2 text-[13px]">
          <span className="chip border-line text-text-dim normal-case">{tpl.kind === "project" ? t("t.kind.project") : t("t.title")}</span>
          <span className="flex-1">{tpl.name}</span>
          <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" onClick={() => actions.run(() => taskApi.useTemplate(tpl.id, { start }))}>
            {t("t.settings.useTemplate")}
          </button>
          <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => actions.run(() => taskApi.removeTemplate(tpl.id))}>
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      ))}
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}

function ImportExport() {
  const t = useT();
  const actions = useTaskActions();
  const [token, setToken] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  async function importFile(file: File) {
    const text = await file.text();
    const name = file.name.toLowerCase();
    const result = await actions.run(async () => {
      if (name.endsWith(".json")) return taskApi.importJson(JSON.parse(text));
      if (name.endsWith(".ics")) return taskApi.importIcs(text);
      return taskApi.importCsv(text);
    });
    if (result) setMessage(t("t.settings.imported", { tasks: result.tasks, skipped: "skipped" in result ? Number(result.skipped) : 0 }));
  }

  return (
    <Section title={t("t.settings.io")} note={t("t.settings.ioNote")}>
      <div className="flex flex-wrap gap-2">
        {[
          ["/api/tasks/export.json", "JSON"],
          ["/api/tasks/export.csv", "CSV"],
          ["/api/tasks/export.md", "Markdown"],
          ["/api/tasks/export.ics", "iCalendar"],
        ].map(([href, label]) => (
          <a key={href} className="btn-ghost px-3 py-1.5 text-[12.5px]" href={href} download>
            <Download className="h-4 w-4" /> {label}
          </a>
        ))}
        <label className="btn-ghost cursor-pointer px-3 py-1.5 text-[12.5px]">
          <Upload className="h-4 w-4" /> {t("t.settings.importFile")}
          <input
            type="file"
            accept=".json,.csv,.ics,text/csv,text/calendar,application/json"
            className="sr-only"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) void importFile(file);
            }}
          />
        </label>
      </div>
      <div className="space-y-2 rounded-xl border border-line p-3">
        <h3 className="text-[13px] font-semibold">{t("t.settings.todoist")}</h3>
        <p className="text-[12px] text-text-dim">{t("t.settings.todoistNote")}</p>
        <div className="flex flex-wrap gap-2">
          <input className="input min-w-0 flex-1 font-mono" type="password" autoComplete="off" placeholder={t("t.settings.todoistToken")} aria-label={t("t.settings.todoistToken")} value={token} onChange={(e) => setToken(e.target.value)} />
          <button
            type="button"
            className="btn-primary"
            disabled={!token.trim() || actions.pending}
            onClick={async () => {
              const result = await actions.run(() => taskApi.importTodoist({ token }));
              if (result) {
                setToken("");
                setMessage(t("t.settings.imported", { tasks: result.tasks, skipped: result.skipped }));
              }
            }}
          >
            {t("t.settings.todoistRun")}
          </button>
        </div>
      </div>
      {message && <p className="text-[12.5px] text-ok">{message}</p>}
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}

function PhoneSection() {
  const t = useT();
  return (
    <Section title={t("t.settings.phone")}>
      <p className="text-[13px] text-text-dim">{t("t.settings.phoneNote")}</p>
    </Section>
  );
}

function TrashAndHistory({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const trash = useTaskTrash().data ?? [];
  const history = useTaskHistory().data ?? [];
  const actions = useTaskActions();
  return (
    <>
      <Section title={t("t.settings.trash")}>
        {trash.length === 0 && <p className="text-[13px] text-text-dim">{t("t.settings.trashEmpty")}</p>}
        <ul className="space-y-1" data-testid="task-trash">
          {trash.map((item) => (
            <li key={`${item.kind}-${item.id}`} className="flex items-center gap-2 text-[13px]">
              <span className="chip border-line text-text-dim normal-case">{item.kind === "project" ? t("t.kind.project") : t("t.title")}</span>
              <span className="flex-1 truncate">{item.title}</span>
              <span className="text-[11.5px] text-text-mute">{formatShortDate(item.deleted_at, tz, lang)}</span>
              <button type="button" className="btn-ghost px-2.5 py-1 text-[12px]" onClick={() => actions.run(() => (item.kind === "project" ? taskApi.restoreProject(item.id) : taskApi.restore(item.id)))}>
                <RotateCcw className="h-3.5 w-3.5" /> {t("t.settings.restore")}
              </button>
            </li>
          ))}
        </ul>
      </Section>
      <Section title={t("t.historyTitle")}>
        <ul className="max-h-72 space-y-1 overflow-y-auto" data-testid="task-history">
          {history.map((h) => (
            <li key={h.group_id} className={`flex items-center gap-2 text-[12.5px] ${h.undone ? "text-text-mute line-through" : ""}`}>
              <span className="w-28 shrink-0 text-text-dim">
                {formatShortDate(h.at, tz, lang)} {formatTime(h.at, tz, lang)}
              </span>
              <span className="flex-1 truncate">{h.summary}</span>
              {h.source !== "user" && <span className="chip border-line text-text-mute normal-case">{h.source}</span>}
              {!h.undone && (
                <button type="button" className="icon-btn h-7 w-7" aria-label={t("common.undo")} title={t("common.undo")} onClick={() => actions.run(() => taskApi.undo(h.group_id))}>
                  <Undo2 className="h-3.5 w-3.5" />
                </button>
              )}
            </li>
          ))}
        </ul>
        <ErrorText>{actions.error}</ErrorText>
      </Section>
    </>
  );
}
