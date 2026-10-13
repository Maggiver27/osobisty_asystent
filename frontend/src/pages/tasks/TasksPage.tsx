import {
  BarChart3,
  CalendarClock,
  CalendarDays,
  CheckCheck,
  Clock3,
  Coffee,
  Filter,
  Flag,
  FolderPlus,
  Inbox,
  ListTodo,
  Pause,
  Repeat2,
  Settings2,
  Sparkles,
  Sun,
  Target,
  Wand2,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router";

import { ErrorText } from "../../components/Form";
import { ErrorBox, Loading } from "../../components/States";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import type { Settings } from "../../lib/types";
import { useNow } from "../../lib/useNow";
import {
  minutesLabel,
  projectPath,
  taskApi,
  useDaySummary,
  useTaskActions,
  useTaskOverview,
  useTasks,
  type GroupBy,
  type Project,
  type QuickTaskPreview,
  type SortBy,
  type Task,
  type TaskQuery,
  type TaskViewKind,
  type ViewName,
} from "../../lib/tasks";
import { GoalsSection, HabitsSection, PlannerSection, ProjectReportSection, ReviewSection, StatsSection } from "./Sections";
import { ProjectEditor } from "./ProjectEditor";
import { TaskDetail } from "./TaskDetail";
import { TaskSettings } from "./TaskSettings";
import { ProjectGantt, ShiftDaysView } from "./Timeline";
import { TaskBoard, TaskList, TaskMatrix, TaskMonth, TaskTable } from "./Views";

const VIEWS: { id: ViewName; icon: typeof Inbox }[] = [
  { id: "inbox", icon: Inbox },
  { id: "today", icon: Sun },
  { id: "upcoming", icon: CalendarDays },
  { id: "my_day", icon: Coffee },
  { id: "next", icon: Flag },
  { id: "waiting", icon: Clock3 },
  { id: "someday", icon: Sparkles },
  { id: "done", icon: CheckCheck },
];
const SECTIONS = [
  { id: "review", icon: Repeat2 },
  { id: "planner", icon: Wand2 },
  { id: "habits", icon: CalendarClock },
  { id: "goals", icon: Target },
  { id: "stats", icon: BarChart3 },
  { id: "settings", icon: Settings2 },
] as const;
const LAYOUT_KEY = "asystent.zadania.uklad";

type Layout = TaskViewKind | "shifts";

function remembered<T extends string>(key: string, fallback: T): T {
  try {
    return (localStorage.getItem(key) as T | null) ?? fallback;
  } catch {
    return fallback;
  }
}

export function TasksPage({ settings }: { settings: Settings }) {
  const t = useT();
  const tz = settings["location.timezone"];
  const overview = useTaskOverview();
  const [params, setParams] = useSearchParams();
  const actions = useTaskActions();
  const [layout, setLayout] = useState<Layout>(() => remembered(LAYOUT_KEY, "list"));
  const [groupBy, setGroupBy] = useState<GroupBy>("none");
  const [sortBy, setSortBy] = useState<SortBy>("due");
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [selecting, setSelecting] = useState(false);
  const [editor, setEditor] = useState<{ project?: Project; kind?: Project["kind"]; parent?: number | null } | null>(null);
  const openId = params.get("t") ? Number(params.get("t")) : null;

  const project = params.get("p") ? Number(params.get("p")) : null;
  const filter = params.get("f") ? Number(params.get("f")) : null;
  const label = params.get("l");
  const section = params.get("s");
  const view = (params.get("v") as ViewName | null) ?? (project || filter || label || section ? null : (settings["tasks.default_view"] ?? "today"));
  const data = overview.data;
  const savedFilter = data?.filters.find((f) => f.id === filter);
  const query: TaskQuery | null = section
    ? null
    : project !== null
      ? { project, closed: layout === "board" || layout === "gantt" }
      : savedFilter
        ? { query: savedFilter.query }
        : label
          ? { label }
          : { view: view ?? "today" };
  const list = useTasks(query ?? {}, query !== null && Boolean(data));

  useEffect(() => {
    try {
      localStorage.setItem(LAYOUT_KEY, layout);
    } catch {
      // układ wraca do listy po odświeżeniu
    }
  }, [layout]);
  useEffect(() => {
    setSelected(new Set());
    setSelecting(false);
  }, [project, filter, label, view, section]);

  const go = (next: Record<string, string>) => setParams(next);
  const open = (id: number) => setParams((p) => (p.set("t", String(id)), p));
  const close = () => setParams((p) => (p.delete("t"), p));

  if (overview.isPending) return <Loading />;
  if (overview.isError || !data) return <ErrorBox onRetry={() => overview.refetch()} />;
  const current = project !== null ? data.projects.find((p) => p.id === project) : undefined;
  const statuses = current?.statuses ?? data.statuses;
  const tasks = list.data?.tasks ?? [];
  const today = data.today;
  const title = current
    ? projectPath(data.projects, current.id)
    : savedFilter
      ? savedFilter.name
      : label
        ? `@${label}`
        : section
          ? t(`t.section.${section}` as TranslationKey)
          : t(`t.view.${view}` as TranslationKey);
  const layouts: Layout[] = current ? ["list", "board", "table", "gantt", "calendar", "matrix"] : ["list", "board", "table", "calendar", "matrix", "shifts"];
  const effective: Layout = layouts.includes(layout) ? layout : "list";
  const common = { tasks, today, projects: data.projects, onOpen: (task: Task) => open(task.id), run: actions.run };

  return (
    <div className="flex min-h-[calc(100dvh-80px)] gap-4 px-4 pb-24 md:px-6 md:pb-6">
      <Sidebar
        current={{ view, project, filter, label, section }}
        onGo={go}
        onNewProject={(kind) => setEditor({ kind })}
        onEditProject={(p) => setEditor({ project: p })}
      />
      <section className="flex min-w-0 flex-1 flex-col gap-3">
        <MobileNav onGo={go} active={view ?? section ?? ""} />
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="min-w-0 truncate font-display text-[22px] font-light tracking-wide" data-testid="tasks-title">
            {current && <span className="mr-2 inline-block h-3 w-3 rounded-full align-middle" style={{ background: current.color }} />}
            {title}
          </h1>
          {current && current.total > 0 && <span className="text-[12px] text-text-dim">{t("t.project.progress", { done: current.done, total: current.total })}</span>}
          {current && (
            <button type="button" className="btn-ghost px-2.5 py-1 text-[12px]" onClick={() => setEditor({ project: current })}>
              <Settings2 className="h-3.5 w-3.5" /> {t("t.project.edit")}
            </button>
          )}
          {!section && (
            <div className="ml-auto flex flex-wrap items-center gap-1.5">
              <select className="input w-auto py-1 text-[12.5px]" aria-label={t("cal.view")} value={effective} onChange={(e) => setLayout(e.target.value as Layout)}>
                {layouts.map((l) => (
                  <option key={l} value={l}>
                    {t(`t.layout.${l}` as TranslationKey)}
                  </option>
                ))}
              </select>
              {effective === "list" && (
                <>
                  <select className="input w-auto py-1 text-[12.5px]" aria-label={t("t.groupBy")} value={groupBy} onChange={(e) => setGroupBy(e.target.value as GroupBy)}>
                    {(["none", "project", "due", "priority", "status", "label"] as const).map((g) => (
                      <option key={g} value={g}>
                        {t("t.groupBy")}: {t(`t.group.${g}`)}
                      </option>
                    ))}
                  </select>
                  <select className="input w-auto py-1 text-[12.5px]" aria-label={t("t.sortBy")} value={sortBy} onChange={(e) => setSortBy(e.target.value as SortBy)}>
                    {(["due", "priority", "manual", "title", "created"] as const).map((s) => (
                      <option key={s} value={s}>
                        {t("t.sortBy")}: {t(`t.sort.${s}`)}
                      </option>
                    ))}
                  </select>
                </>
              )}
              <button type="button" className={`btn-ghost px-2.5 py-1 text-[12px] ${selecting ? "border-glow" : ""}`} aria-pressed={selecting} onClick={() => (setSelecting(!selecting), setSelected(new Set()))}>
                {t("t.select")}
              </button>
            </div>
          )}
        </div>

        {!section && <QuickAdd defaults={{ project_id: project ?? null, ...(view === "today" || view === "my_day" ? { due: today } : {}) }} />}
        {data.timer && <RunningTimer title={data.timer.title} started={data.timer.started_at} kind={data.timer.kind} onStop={() => actions.run(() => taskApi.stopTimer())} onOpen={() => open(data.timer!.task_id)} />}
        {view === "today" && !section && <DayBanner />}
        {(view === "today" || view === "overdue") && tasks.some((x) => x.overdue) && (
          <div>
            <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" onClick={() => actions.run(() => taskApi.postponeOverdue())}>
              {t("t.postpone")}
            </button>
          </div>
        )}
        {selecting && selected.size > 0 && <BulkBar ids={[...selected]} projects={data.projects} run={actions.run} onDone={() => setSelected(new Set())} />}
        <ErrorText>{actions.error}</ErrorText>

        {section === "review" && <ReviewSection onOpen={open} tz={tz} />}
        {section === "planner" && <PlannerSection tz={tz} />}
        {section === "habits" && <HabitsSection />}
        {section === "goals" && <GoalsSection />}
        {section === "stats" && <StatsSection />}
        {section === "settings" && <TaskSettings settings={settings} />}
        {section === "report" && current && <ProjectReportSection projectId={current.id} />}
        {!section && list.isPending && <Loading />}
        {!section && !list.isPending && (
          <div className="glass min-h-[300px] p-2 md:p-3">
            {effective === "list" && (
              <TaskList
                {...common}
                groupBy={groupBy}
                sortBy={view === "upcoming" && groupBy === "none" ? "due" : sortBy}
                sections={current ? data.sections.filter((s) => s.project_id === current.id) : undefined}
                tree={Boolean(current)}
                showProject={!current}
                selected={selected}
                selecting={selecting}
                onSelect={(id, on) => setSelected((prev) => (on ? new Set(prev).add(id) : new Set([...prev].filter((x) => x !== id))))}
                statuses={statuses}
              />
            )}
            {effective === "board" && <TaskBoard {...common} statuses={statuses} wip={current?.wip ?? {}} />}
            {effective === "table" && <TaskTable {...common} statuses={statuses} project={current} />}
            {effective === "matrix" && <TaskMatrix {...common} />}
            {effective === "calendar" && <TaskMonth {...common} />}
            {effective === "gantt" && current && <ProjectGantt projectId={current.id} today={today} run={actions.run} onOpen={open} />}
            {effective === "shifts" && <ShiftDaysView tasks={tasks} today={today} run={actions.run} onOpen={(task) => open(task.id)} />}
            {view === "today" && effective === "list" && tasks.length === 0 && <p className="py-2 text-center text-[13px] text-ok">{t("t.emptyToday")}</p>}
          </div>
        )}
        {current && !section && <ProjectFooter project={current} run={actions.run} />}
      </section>
      {openId !== null && <TaskDetail key={openId} id={openId} tz={tz} onClose={close} onOpen={open} />}
      {editor && (
        <ProjectEditor
          project={editor.project}
          kind={editor.kind}
          parentId={editor.parent}
          projects={data.projects}
          sections={data.sections}
          onClose={() => setEditor(null)}
          onSaved={(p) => !editor.project && go({ p: String(p.id) })}
        />
      )}
    </div>
  );
}

function Sidebar({
  current,
  onGo,
  onNewProject,
  onEditProject,
}: {
  current: { view: ViewName | null; project: number | null; filter: number | null; label: string | null; section: string | null };
  onGo: (p: Record<string, string>) => void;
  onNewProject: (kind: Project["kind"]) => void;
  onEditProject: (p: Project) => void;
}) {
  const t = useT();
  const data = useTaskOverview().data!;
  const [showArchived, setShowArchived] = useState(false);
  const children = useMemo(() => {
    const map = new Map<number | null, Project[]>();
    for (const p of data.projects) if (showArchived || p.status !== "archived") map.set(p.parent_id, [...(map.get(p.parent_id) ?? []), p]);
    return map;
  }, [data.projects, showArchived]);
  const item = (active: boolean) => `flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-[13px] ${active ? "bg-accent/20 text-text" : "text-text-dim hover:bg-white/5 hover:text-text"}`;

  function tree(parent: number | null, depth: number): React.ReactNode {
    return (children.get(parent) ?? []).map((p) => (
      <div key={p.id}>
        <button type="button" className={item(current.project === p.id)} style={{ paddingLeft: 8 + depth * 14 }} onClick={() => onGo({ p: String(p.id) })} onDoubleClick={() => onEditProject(p)} data-testid={`project-${p.name}`}>
          <span className={`h-2.5 w-2.5 shrink-0 ${p.kind === "area" ? "rounded-sm" : p.kind === "list" ? "rotate-45" : "rounded-full"}`} style={{ background: p.color }} />
          <span className={`flex-1 truncate ${p.status === "archived" ? "line-through" : ""}`}>{p.name}</span>
          {p.total > 0 && <span className="text-[11px] text-text-mute tabular-nums">{p.total - p.done}</span>}
        </button>
        {tree(p.id, depth + 1)}
      </div>
    ));
  }

  return (
    <aside className="hidden w-[240px] shrink-0 flex-col gap-3 overflow-y-auto lg:flex" data-testid="tasks-sidebar">
      <nav className="glass space-y-0.5 p-2" aria-label={t("t.title")}>
        {VIEWS.map(({ id, icon: Icon }) => (
          <button key={id} type="button" className={item(current.view === id && !current.section)} onClick={() => onGo({ v: id })}>
            <Icon className="h-4 w-4" />
            <span className="flex-1">{t(`t.view.${id}`)}</span>
            {id in data.counts && data.counts[id as keyof typeof data.counts] > 0 && (
              <span className={`text-[11px] tabular-nums ${id === "today" && data.counts.overdue ? "text-hot" : "text-text-mute"}`}>{data.counts[id as keyof typeof data.counts]}</span>
            )}
          </button>
        ))}
      </nav>
      <nav className="glass space-y-0.5 p-2">
        {SECTIONS.map(({ id, icon: Icon }) => (
          <button key={id} type="button" className={item(current.section === id)} onClick={() => onGo({ s: id })}>
            <Icon className="h-4 w-4" /> {t(`t.section.${id}`)}
          </button>
        ))}
      </nav>
      <div className="glass p-2">
        <div className="mb-1 flex items-center justify-between px-1">
          <h2 className="card-title">{t("t.projects")}</h2>
          <div className="flex gap-1">
            <button type="button" className="icon-btn h-7 w-7" aria-label={t("t.newProject")} title={t("t.newProject")} onClick={() => onNewProject("project")}>
              <FolderPlus className="h-3.5 w-3.5" />
            </button>
            <button type="button" className="icon-btn h-7 w-7" aria-label={t("t.newList")} title={t("t.newList")} onClick={() => onNewProject("list")}>
              <ListTodo className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
        {tree(null, 0)}
        {data.projects.some((p) => p.status === "archived") && (
          <button type="button" className="mt-1 px-2 text-[11.5px] text-text-mute hover:text-text" onClick={() => setShowArchived(!showArchived)}>
            {showArchived ? "−" : "+"} {t("t.project.archive")}
          </button>
        )}
      </div>
      {data.filters.length > 0 && (
        <div className="glass p-2">
          <h2 className="card-title mb-1 px-1">{t("t.filters")}</h2>
          {data.filters.map((f) => (
            <button key={f.id} type="button" className={item(current.filter === f.id)} onClick={() => onGo({ f: String(f.id) })} title={f.query}>
              <Filter className="h-3.5 w-3.5" style={{ color: f.color }} /> <span className="truncate">{f.name}</span>
            </button>
          ))}
        </div>
      )}
      {data.labels.length > 0 && (
        <div className="glass p-2">
          <h2 className="card-title mb-1 px-1">{t("t.labels")}</h2>
          <div className="flex flex-wrap gap-1 px-1">
            {data.labels.map((l) => (
              <button key={l.name} type="button" className={`chip gap-1 normal-case ${current.label === l.name ? "border-glow text-text" : "border-line text-text-dim"}`} onClick={() => onGo({ l: l.name })}>
                @{l.name} <span className="text-text-mute">{l.count}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </aside>
  );
}

function MobileNav({ onGo, active }: { onGo: (p: Record<string, string>) => void; active: string }) {
  const t = useT();
  const data = useTaskOverview().data!;
  return (
    <div className="flex gap-1.5 overflow-x-auto pb-1 lg:hidden" data-testid="tasks-mobile-nav">
      {VIEWS.map(({ id }) => (
        <button key={id} type="button" className={`chip shrink-0 normal-case ${active === id ? "border-glow text-text" : "border-line text-text-dim"}`} onClick={() => onGo({ v: id })}>
          {t(`t.view.${id}`)}
        </button>
      ))}
      {SECTIONS.map(({ id }) => (
        <button key={id} type="button" className={`chip shrink-0 normal-case ${active === id ? "border-glow text-text" : "border-line text-text-dim"}`} onClick={() => onGo({ s: id })}>
          {t(`t.section.${id}`)}
        </button>
      ))}
      <select className="input w-auto shrink-0 py-0.5 text-[12px]" aria-label={t("t.projects")} value="" onChange={(e) => e.target.value && onGo({ p: e.target.value })}>
        <option value="">{t("t.projects")}…</option>
        {data.projects.map((p) => (
          <option key={p.id} value={p.id}>
            {projectPath(data.projects, p.id)}
          </option>
        ))}
      </select>
    </div>
  );
}

function QuickAdd({ defaults }: { defaults: Partial<Task> }) {
  const t = useT();
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<QuickTaskPreview | null>(null);
  const actions = useTaskActions();

  useEffect(() => {
    if (!text.trim()) {
      setPreview(null);
      return;
    }
    const id = setTimeout(() => {
      taskApi.quick(text).then(setPreview, () => setPreview(null));
    }, 250);
    return () => clearTimeout(id);
  }, [text]);

  async function add() {
    if (!text.trim()) return;
    const result = await actions.run(() => taskApi.quick(text, true, defaults));
    if (result?.created) {
      setText("");
      setPreview(null);
    }
  }

  return (
    <div>
      <form
        className="glass flex items-center gap-2 px-3 py-1.5"
        onSubmit={(e) => {
          e.preventDefault();
          void add();
        }}
      >
        <Sparkles className="h-4 w-4 shrink-0 text-glow" />
        <input className="min-w-0 flex-1 bg-transparent py-1 text-[13.5px] outline-none placeholder:text-text-mute" placeholder={t("t.quick.placeholder")} aria-label={t("t.quick.label")} value={text} onChange={(e) => setText(e.target.value)} />
        <button type="submit" className="btn-primary px-3 py-1 text-[12.5px]" disabled={!text.trim() || actions.pending}>
          {t("t.quick.add")}
        </button>
      </form>
      {preview && preview.recognized.length > 0 && (
        <div className="mt-1 flex flex-wrap gap-1 px-1" data-testid="task-quick-preview">
          {preview.recognized.map((r, i) => (
            <span key={i} className="chip border-line text-text-dim normal-case">
              {r.text}
            </span>
          ))}
          {preview.task.new_project && <span className="chip border-warm/60 text-warm normal-case">#{preview.task.new_project} · {t("t.quick.newProject")}</span>}
        </div>
      )}
      <ErrorText>{actions.error}</ErrorText>
    </div>
  );
}

function RunningTimer({ title, started, kind, onStop, onOpen }: { title: string; started: string; kind: string; onStop: () => void; onOpen: () => void }) {
  const t = useT();
  const now = useNow(1000);
  const seconds = Math.max(0, Math.floor((now.getTime() - Date.parse(started)) / 1000));
  const limit = kind === "pomodoro" ? 25 * 60 : null;
  const shown = limit ? Math.max(0, limit - seconds) : seconds;
  const clock = `${String(Math.floor(shown / 60)).padStart(2, "0")}:${String(shown % 60).padStart(2, "0")}`;
  useEffect(() => {
    if (limit && seconds === limit && "Notification" in window && Notification.permission === "granted") new Notification(t("t.pomodoroBreak"), { body: title });
  }, [seconds === limit]);
  return (
    <div className="glass flex items-center gap-3 px-3 py-2 text-[13px]" data-testid="running-timer">
      <span className={`font-display text-[20px] tabular-nums ${limit && seconds >= limit ? "text-ok" : "text-glow"}`}>{clock}</span>
      <button type="button" className="min-w-0 flex-1 truncate text-left hover:underline" onClick={onOpen}>
        {t("t.running", { title })}
        {limit && seconds >= limit ? ` · ${t("t.pomodoroBreak")}` : ""}
      </button>
      <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" onClick={onStop}>
        <Pause className="h-4 w-4" /> {t("t.stopTimer")}
      </button>
    </div>
  );
}

function DayBanner() {
  const t = useT();
  const day = useDaySummary().data;
  if (!day) return null;
  const free = minutesLabel(Math.min(day.capacity, day.free_minutes)) || "0 min";
  const due = minutesLabel(day.due_minutes) || "0 min";
  return (
    <p className={`px-1 text-[12.5px] ${day.overloaded ? "text-warm" : "text-text-dim"}`} data-testid="day-banner">
      {day.overloaded ? t("t.day.overloaded", { due, free }) : t("t.day.summary", { free, due })}
      {day.shifts.length > 0 && ` · ${t("t.day.working", { shifts: day.shifts.join(", ") })}`}
      {day.after_night && ` · ${t("t.shift.afterNight")}`}
    </p>
  );
}

function BulkBar({ ids, projects, run, onDone }: { ids: number[]; projects: Project[]; run: <R>(fn: () => Promise<R>) => Promise<R | undefined>; onDone: () => void }) {
  const t = useT();
  const lang = useLang();
  const apply = async (data: Record<string, unknown>) => (await run(() => taskApi.bulk(ids, data))) && onDone();
  return (
    <div className="glass flex flex-wrap items-center gap-2 px-3 py-2 text-[12.5px]" data-testid="bulk-bar">
      <span className="font-semibold">{t("t.selected", { n: ids.length })}</span>
      <button type="button" className="btn-ghost px-2.5 py-1" onClick={async () => (await run(() => Promise.all(ids.map((id) => taskApi.complete(id).catch(() => null))))) && onDone()}>
        {t("t.bulk.complete")}
      </button>
      <select className="input w-auto py-1" aria-label={t("t.bulk.priority")} value="" onChange={(e) => e.target.value && apply({ priority: Number(e.target.value) })}>
        <option value="">{t("t.bulk.priority")}</option>
        {[1, 2, 3, 4].map((p) => (
          <option key={p} value={p}>
            P{p}
          </option>
        ))}
      </select>
      <select className="input w-auto py-1" aria-label={t("t.bulk.project")} value="" onChange={(e) => e.target.value && apply({ project_id: e.target.value === "inbox" ? null : Number(e.target.value) })}>
        <option value="">{t("t.bulk.project")}</option>
        <option value="inbox">{t("t.inbox")}</option>
        {projects.map((p) => (
          <option key={p.id} value={p.id}>
            {projectPath(projects, p.id)}
          </option>
        ))}
      </select>
      <input className="input w-auto py-1" type="date" aria-label={t("t.bulk.due")} lang={lang} onChange={(e) => e.target.value && apply({ due: e.target.value })} />
      <input
        className="input w-36 py-1"
        placeholder={t("t.bulk.label")}
        aria-label={t("t.bulk.label")}
        onKeyDown={(e) => {
          if (e.key === "Enter" && e.currentTarget.value.trim()) {
            e.preventDefault();
            void apply({ add_labels: [e.currentTarget.value.trim()] });
          }
        }}
      />
      <button type="button" className="btn-ghost px-2.5 py-1 text-hot" onClick={async () => (await run(() => Promise.all(ids.map((id) => taskApi.remove(id))))) && onDone()}>
        {t("t.bulk.delete")}
      </button>
      <button type="button" className="btn-ghost ml-auto px-2.5 py-1" onClick={onDone}>
        {t("t.bulk.clear")}
      </button>
    </div>
  );
}

function ProjectFooter({ project, run }: { project: Project; run: <R>(fn: () => Promise<R>) => Promise<R | undefined> }) {
  const t = useT();
  return (
    <div className="flex flex-wrap gap-2 text-[12.5px]">
      <a className="btn-ghost px-3 py-1" href={`/api/tasks/export.md?project=${project.id}`} download>
        Markdown
      </a>
      <a className="btn-ghost px-3 py-1" href={`/api/tasks/export.ics?project=${project.id}`} download>
        .ics
      </a>
      {project.kind === "project" && (
        <>
          <button type="button" className="btn-ghost px-3 py-1" onClick={() => run(() => taskApi.baseline(project.id))}>
            {t("t.project.baseline")}
          </button>
          <button type="button" className="btn-ghost px-3 py-1" onClick={() => run(() => taskApi.projectTemplate(project.id))}>
            {t("t.project.saveTemplate")}
          </button>
          <ProjectReportLink projectId={project.id} />
        </>
      )}
    </div>
  );
}

function ProjectReportLink({ projectId }: { projectId: number }) {
  const t = useT();
  const [, setParams] = useSearchParams();
  return (
    <button type="button" className="btn-ghost px-3 py-1" onClick={() => setParams({ p: String(projectId), s: "report" })}>
      {t("t.project.report")}
    </button>
  );
}
