import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState, type DragEvent } from "react";

import { addMonths, dayLabel, monthGrid, monthStart, sameMonth, type Day } from "../../lib/days";
import { capitalize } from "../../lib/format";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import { dueDay, groupTasks, PRIORITY_COLORS, sortTasks, taskApi, type GroupBy, type Project, type Section, type SortBy, type StatusDef, type Task } from "../../lib/tasks";
import { CheckCircle, TaskRow } from "./TaskRow";

type Run = <R>(fn: () => Promise<R>) => Promise<R | undefined>;

type Common = {
  tasks: Task[];
  today: Day;
  projects: Project[];
  onOpen: (task: Task) => void;
  run: Run;
};

export function toggle(run: Run, task: Task) {
  return run<unknown>(() => (task.completed ? taskApi.reopen(task.id) : taskApi.complete(task.id)));
}

export function star(run: Run, task: Task, today: Day) {
  return run(() => taskApi.top3(task.id, task.top3 !== today));
}

// --- lista ----------------------------------------------------------------------------------------------

type ListProps = Common & {
  groupBy: GroupBy;
  sortBy: SortBy;
  sections?: Section[];
  tree?: boolean;
  showProject?: boolean;
  selected: Set<number>;
  selecting: boolean;
  onSelect: (id: number, on: boolean) => void;
  statuses: StatusDef[];
};

export function TaskList({ tasks, today, projects, onOpen, run, groupBy, sortBy, sections, tree, showProject, selected, selecting, onSelect, statuses }: ListProps) {
  const t = useT();
  const lang = useLang();
  const byId = new Map(projects.map((p) => [p.id, p]));
  const ids = new Set(tasks.map((x) => x.id));
  const roots = tree ? tasks.filter((x) => !x.parent_id || !ids.has(x.parent_id)) : tasks;
  const children = new Map<number, Task[]>();
  if (tree) for (const x of tasks) if (x.parent_id && ids.has(x.parent_id)) children.set(x.parent_id, [...(children.get(x.parent_id) ?? []), x]);

  const labels = {
    project: (id: number | null) => (id === null ? t("t.inbox") : (byId.get(id)?.name ?? "?")),
    status: (id: string) => statuses.find((s) => s.id === id)?.name ?? id,
    due: (day: Day | null) =>
      day === ("overdue" as Day) ? t("t.overdue") : day === null ? t("t.noDate") : capitalize(dayLabel(day, lang, { weekday: "long", day: "numeric", month: "long" })),
  };
  let groups = groupTasks(sortTasks(roots, sortBy), groupBy, today, labels);
  if (sections && sections.length && groupBy === "none") {
    const sorted = sortTasks(roots, sortBy);
    groups = [
      { key: "s-none", title: "", tasks: sorted.filter((x) => !x.section_id) },
      ...sections.map((s) => ({ key: `s-${s.id}`, title: s.name, tasks: sorted.filter((x) => x.section_id === s.id) })),
    ];
  }

  function render(task: Task, depth: number): React.ReactNode {
    return (
      <div key={task.id}>
        <TaskRow
          task={task}
          today={today}
          projects={byId}
          showProject={showProject}
          selecting={selecting}
          selected={selected.has(task.id)}
          onSelect={(on) => onSelect(task.id, on)}
          onOpen={onOpen}
          onToggle={(x) => toggle(run, x)}
          onStar={(x) => star(run, x, today)}
          depth={depth}
        />
        {sortTasks(children.get(task.id) ?? [], "manual").map((c) => render(c, depth + 1))}
      </div>
    );
  }

  if (!tasks.length) return <p className="px-2 py-6 text-center text-[13px] text-text-dim">{t("t.empty")}</p>;
  return (
    <div className="space-y-3" role="list" data-testid="task-list">
      {groups
        .filter((g) => g.tasks.length || g.title)
        .map((group) => (
          <section key={group.key}>
            {group.title && <h3 className="mb-1 border-b border-line/70 px-2 pb-1 text-[12.5px] font-semibold text-text-dim">{group.title} <span className="text-text-mute">{group.tasks.length}</span></h3>}
            {group.tasks.map((task) => render(task, 0))}
          </section>
        ))}
    </div>
  );
}

// --- tablica --------------------------------------------------------------------------------------------

export function TaskBoard({ tasks, today, projects, onOpen, run, statuses, wip }: Common & { statuses: StatusDef[]; wip: Record<string, number> }) {
  const t = useT();
  const [over, setOver] = useState<string | null>(null);
  const byId = new Map(projects.map((p) => [p.id, p]));
  const top = tasks.filter((x) => !x.parent_id);
  return (
    <div className="flex min-h-[420px] gap-3 overflow-x-auto pb-2" data-testid="task-board">
      {statuses.map((status) => {
        const items = sortTasks(top.filter((x) => x.status === status.id || (status.done && x.completed && !statuses.some((s) => s.id === x.status && s.id !== status.id && s.done))), "priority");
        const limit = wip[status.id];
        return (
          <div
            key={status.id}
            data-status={status.id}
            onDragOver={(e) => (e.preventDefault(), setOver(status.id))}
            onDragLeave={() => setOver(null)}
            onDrop={(e: DragEvent) => {
              e.preventDefault();
              setOver(null);
              const id = Number(e.dataTransfer.getData("text/task"));
              const task = tasks.find((x) => x.id === id);
              if (task && task.status !== status.id) void run(() => taskApi.update(id, { status: status.id, ...(status.done ? {} : { completed: false }) }));
            }}
            className={`flex w-[270px] shrink-0 flex-col rounded-xl border p-2 ${over === status.id ? "border-glow bg-accent/10" : "border-line bg-white/[0.02]"}`}
          >
            <h3 className="mb-2 flex items-center justify-between px-1 text-[12.5px] font-semibold">
              {status.name}
              <span className={`text-[11px] ${limit && items.length > limit ? "text-hot" : "text-text-mute"}`}>
                {items.length}
                {limit ? ` / ${t("t.project.wip", { n: limit })}` : ""}
              </span>
            </h3>
            <div className="space-y-1.5">
              {items.map((task) => (
                <div key={task.id} className="glass rounded-lg">
                  <TaskRow task={task} today={today} projects={byId} onOpen={onOpen} onToggle={(x) => toggle(run, x)} draggable />
                </div>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}

// --- tabela ---------------------------------------------------------------------------------------------

export function TaskTable({ tasks, projects, onOpen, run, statuses, project }: Common & { statuses: StatusDef[]; project?: Project }) {
  const t = useT();
  const fields = project?.fields ?? [];
  const save = (task: Task, data: Partial<Task>) => run(() => taskApi.update(task.id, data));
  return (
    <div className="overflow-x-auto" data-testid="task-table">
      <table className="w-full min-w-[760px] border-collapse text-[12.5px]">
        <thead>
          <tr className="border-b border-line text-left text-text-dim">
            <th className="w-8 p-1.5" />
            <th className="p-1.5">{t("t.field.title")}</th>
            {!project && <th className="p-1.5">{t("t.field.project")}</th>}
            <th className="p-1.5">{t("t.field.due")}</th>
            <th className="p-1.5">{t("t.field.priority")}</th>
            <th className="p-1.5">{t("t.field.status")}</th>
            <th className="p-1.5">{t("t.field.estimate")}</th>
            {fields.map((f) => (
              <th key={f.id} className="p-1.5">
                {f.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sortTasks(tasks, "due").map((task) => (
            <tr key={`${task.id}-${task.updated_at}`} className="border-b border-line/40 hover:bg-white/[0.03]">
              <td className="p-1.5">
                <CheckCircle task={task} size={18} onToggle={() => toggle(run, task)} />
              </td>
              <td className="p-1.5">
                <input className="w-full bg-transparent outline-none focus:underline" defaultValue={task.title} aria-label={t("t.field.title")} onBlur={(e) => e.target.value.trim() && e.target.value !== task.title && save(task, { title: e.target.value })} onDoubleClick={() => onOpen(task)} />
              </td>
              {!project && <td className="p-1.5 text-text-dim">{projects.find((p) => p.id === task.project_id)?.name ?? t("t.inbox")}</td>}
              <td className="p-1.5">
                <input type="date" className="bg-transparent outline-none" defaultValue={task.due?.slice(0, 10) ?? ""} aria-label={t("t.field.due")} onChange={(e) => save(task, { due: e.target.value ? e.target.value + (task.due?.slice(10) ?? "") : null })} />
              </td>
              <td className="p-1.5">
                <select className="bg-transparent" value={task.priority} aria-label={t("t.field.priority")} style={{ color: PRIORITY_COLORS[task.priority] }} onChange={(e) => save(task, { priority: Number(e.target.value) as Task["priority"] })}>
                  {[1, 2, 3, 4].map((p) => (
                    <option key={p} value={p}>
                      P{p}
                    </option>
                  ))}
                </select>
              </td>
              <td className="p-1.5">
                <select className="bg-transparent" value={task.status} aria-label={t("t.field.status")} onChange={(e) => save(task, { status: e.target.value })}>
                  {statuses.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </td>
              <td className="p-1.5">
                <input type="number" className="w-20 bg-transparent outline-none" defaultValue={task.estimate_minutes ?? ""} aria-label={t("t.field.estimate")} onBlur={(e) => save(task, { estimate_minutes: e.target.value ? Number(e.target.value) : null })} />
              </td>
              {fields.map((f) => (
                <td key={f.id} className="p-1.5">
                  <input className="w-28 bg-transparent outline-none" defaultValue={String(task.custom[f.id] ?? "")} aria-label={f.name} onBlur={(e) => save(task, { custom: { ...task.custom, [f.id]: e.target.value || null } })} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// --- macierz Eisenhowera ------------------------------------------------------------------------------

const QUADRANTS = [
  { id: "do", urgent: true, important: true, color: "#ef4444" },
  { id: "plan", urgent: false, important: true, color: "#3b82f6" },
  { id: "delegate", urgent: true, important: false, color: "#f59e0b" },
  { id: "drop", urgent: false, important: false, color: "#64748b" },
] as const;

export function TaskMatrix({ tasks, today, projects, onOpen, run }: Common) {
  const t = useT();
  const byId = new Map(projects.map((p) => [p.id, p]));
  return (
    <div className="grid gap-3 md:grid-cols-2" data-testid="task-matrix">
      {QUADRANTS.map((q) => {
        const items = sortTasks(tasks.filter((x) => !x.completed && x.is_urgent === q.urgent && x.is_important === q.important), "due");
        return (
          <div
            key={q.id}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const id = Number(e.dataTransfer.getData("text/task"));
              if (id) void run(() => taskApi.update(id, { urgent: q.urgent, important: q.important }));
            }}
            className="min-h-[180px] rounded-xl border p-2"
            style={{ borderColor: `${q.color}66`, background: `${q.color}0d` }}
          >
            <h3 className="mb-1 px-1 text-[12.5px] font-semibold" style={{ color: q.color }}>
              {t(`t.matrix.${q.id}` as TranslationKey)} · <span className="font-normal text-text-dim">{q.important ? t("t.important") : t("t.notImportant")}, {q.urgent ? t("t.urgent") : t("t.notUrgent")}</span>
            </h3>
            {items.map((task) => (
              <TaskRow key={task.id} task={task} today={today} projects={byId} onOpen={onOpen} onToggle={(x) => toggle(run, x)} draggable showProject />
            ))}
          </div>
        );
      })}
    </div>
  );
}

// --- kalendarz miesiąca ---------------------------------------------------------------------------------

export function TaskMonth({ tasks, today, onOpen, run }: Common) {
  const lang = useLang();
  const t = useT();
  const [month, setMonth] = useState(monthStart(today));
  const [over, setOver] = useState<Day | null>(null);
  const days = monthGrid(month);
  return (
    <div className="space-y-2" data-testid="task-month">
      <div className="flex items-center gap-2">
        <button type="button" className="icon-btn" aria-label={t("cal.prev")} onClick={() => setMonth(addMonths(month, -1))}>
          <ChevronLeft className="h-4 w-4" />
        </button>
        <button type="button" className="icon-btn" aria-label={t("cal.next")} onClick={() => setMonth(addMonths(month, 1))}>
          <ChevronRight className="h-4 w-4" />
        </button>
        <span className="text-[14px] font-semibold capitalize">{dayLabel(month, lang, { month: "long", year: "numeric" })}</span>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center text-[11px] text-text-mute uppercase">
        {days.slice(0, 7).map((d) => (
          <span key={d}>{dayLabel(d, lang, { weekday: "short" })}</span>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-1">
        {days.map((day) => {
          const items = tasks.filter((x) => dueDay(x) === day);
          return (
            <div
              key={day}
              data-day={day}
              onDragOver={(e) => (e.preventDefault(), setOver(day))}
              onDragLeave={() => setOver(null)}
              onDrop={(e) => {
                e.preventDefault();
                setOver(null);
                const id = Number(e.dataTransfer.getData("text/task"));
                const task = tasks.find((x) => x.id === id);
                if (task) void run(() => taskApi.update(id, { due: day + (task.due?.slice(10) ?? "") }));
              }}
              className={`min-h-[86px] overflow-hidden rounded-lg border p-1 ${day === today ? "border-glow/80" : "border-line/60"} ${sameMonth(day, month) ? "" : "opacity-45"} ${over === day ? "bg-accent/15" : ""}`}
            >
              <div className="text-[11.5px] text-text-dim tabular-nums">{Number(day.slice(8))}</div>
              {items.slice(0, 4).map((task) => (
                <button
                  key={task.id}
                  type="button"
                  draggable
                  onDragStart={(e) => e.dataTransfer.setData("text/task", String(task.id))}
                  onClick={() => onOpen(task)}
                  className={`block w-full truncate rounded px-1 text-left text-[11px] ${task.completed ? "text-text-dim line-through" : ""}`}
                  style={{ borderLeft: `3px solid ${PRIORITY_COLORS[task.priority]}` }}
                >
                  {task.title}
                </button>
              ))}
              {items.length > 4 && <div className="px-1 text-[10.5px] text-text-mute">+{items.length - 4}</div>}
            </div>
          );
        })}
      </div>
    </div>
  );
}

