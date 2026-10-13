// Zadania i projekty (etap 4): typy odpowiedzi /api/tasks i /api/planner, zapytania, zapisy, pomocnicze obliczenia.

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "./api";
import type { ShiftRule } from "./calendar";
import { addDays, diffDays, type Day } from "./days";

export type StatusDef = { id: string; name: string; done: boolean };
export type FieldDef = { id: string; name: string; type: "text" | "number" | "money" | "date" | "select" | "person" | "link"; options: string[] };

export type Project = {
  id: number;
  parent_id: number | null;
  kind: "area" | "project" | "list";
  name: string;
  color: string;
  icon: string;
  description: string;
  status: "active" | "done" | "archived";
  start_date: string | null;
  due_date: string | null;
  goal_id: number | null;
  statuses: StatusDef[];
  custom_statuses: boolean;
  fields: FieldDef[];
  wip: Record<string, number>;
  view: TaskViewKind;
  private: boolean;
  caldav: boolean;
  sort_order: number;
  done: number;
  total: number;
  progress: number;
};

export type Section = { id: number; project_id: number; name: string; sort_order: number };
export type SavedFilter = { id: number; name: string; query: string; view: string; group_by: string; sort_by: string; color: string; sort_order: number };

export type ChecklistItem = { text: string; done: boolean };
export type Reminder = { minutes?: number; at?: string };
export type Link = { title: string; url: string };

export type TaskInput = {
  project_id: number | null;
  section_id: number | null;
  parent_id: number | null;
  title: string;
  notes: string;
  checklist: ChecklistItem[];
  labels: string[];
  priority: 1 | 2 | 3 | 4;
  status: string;
  due: string | null;
  deadline: string | null;
  start_date: string | null;
  estimate_minutes: number | null;
  spent_minutes: number;
  energy: "high" | "low" | null;
  location: string;
  color: string | null;
  links: Link[];
  urgent: boolean | null;
  important: boolean | null;
  waiting_for: string;
  rrule: string | null;
  repeat_from: "due" | "done";
  shift_rule: ShiftRule | null;
  reminders: Reminder[];
  custom: Record<string, unknown>;
  my_day: string | null;
  top3: string | null;
  milestone: boolean;
  private: boolean;
  sort_order: number;
};

export type Task = TaskInput & {
  id: number;
  uid: string;
  repeat_anchor: string | null;
  completed: boolean;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  deleted_at: string | null;
  recurring: boolean;
  overdue: boolean;
  blocked: boolean;
  is_urgent: boolean;
  is_important: boolean;
  subtasks_done: number;
  subtasks_total: number;
  checklist_done: number;
  block_event_id: number | null;
  baseline_start: string | null;
  baseline_due: string | null;
};

export type Dependency = { id: number; task_id: number; depends_on_id: number; kind: "FS" | "SS" | "FF"; lag_days: number; title: string; direction: "before" | "after"; done: boolean };
export type Comment = { id: number; task_id: number; text: string; created_at: string };
export type TimeEntry = { id: number; task_id: number; started_at: string; ended_at: string | null; minutes: number; kind: string };
export type TaskHistoryItem = { at: string; summary: string; source: string; action: string; fields: string[]; undone: boolean; group_id: string };

export type TaskDetail = Task & { subtasks: Task[]; dependencies: Dependency[]; comments: Comment[]; time_entries: TimeEntry[]; history: TaskHistoryItem[] };

export type Timer = { id: number; task_id: number; title: string; kind: "timer" | "pomodoro"; started_at: string } | null;

export type Overview = {
  today: Day;
  projects: Project[];
  sections: Section[];
  filters: SavedFilter[];
  counts: Record<"inbox" | "today" | "overdue" | "upcoming" | "my_day" | "waiting" | "someday" | "nodate", number>;
  labels: { name: string; count: number }[];
  timer: Timer;
  statuses: StatusDef[];
};

export type ViewName = "today" | "upcoming" | "overdue" | "inbox" | "nodate" | "waiting" | "someday" | "my_day" | "next" | "done" | "all";
export type TaskViewKind = "list" | "board" | "table" | "gantt" | "calendar" | "matrix";

export type TaskQuery = { view?: ViewName; project?: number; query?: string; label?: string; closed?: boolean };

export type QuickTaskPreview = { task: Partial<TaskInput> & { new_project?: string }; recognized: { type: string; text: string }[]; problems: string[]; created?: Task };

export type ScheduleItem = {
  id: number;
  title: string;
  parent_id: number | null;
  section_id: number | null;
  milestone: boolean;
  completed: boolean;
  start: Day;
  end: Day;
  planned_start: Day | null;
  planned_due: Day | null;
  baseline_start: Day | null;
  baseline_due: Day | null;
  baseline_delay_days: number | null;
  slack_days: number;
  critical: boolean;
  late: boolean;
  priority: number;
  estimate_minutes: number | null;
};
export type Schedule = { project_id: number; start: Day; forecast_end: Day; due_date: Day | null; delay_days: number; items: ScheduleItem[]; dependencies: { id: number; task_id: number; depends_on_id: number; kind: string; lag_days: number }[]; critical_path: number[] };

export type ProjectNote = { id: number; project_id: number; kind: "risk" | "decision"; title: string; detail: string; status: string; level: string; day: string };
export type ProjectReport = {
  project: Project;
  total: number;
  done: number;
  progress: number;
  by_status: Record<string, number>;
  overdue: { id: number; title: string; due: string }[];
  milestones: { id: number; title: string; due: string | null; done: boolean }[];
  forecast_end: Day;
  delay_days: number;
  critical_path: string[];
  estimate_minutes: number;
  spent_minutes: number;
  burndown: { week_end: Day; remaining: number; done: number }[];
  risks: ProjectNote[];
  decisions: ProjectNote[];
};

export type Template = { id: number; name: string; kind: "task" | "project"; data: Record<string, unknown> };
export type KeyResult = { name: string; target: number; current: number; unit: string };
export type Goal = { id: number; name: string; period: string; description: string; key_results: KeyResult[]; color: string; status: "active" | "done" | "dropped"; projects: { id: number; name: string }[]; progress: number };
export type Habit = {
  id: number;
  name: string;
  icon: string;
  color: string;
  period: "day" | "week" | "month";
  target: number;
  minutes: number;
  when: "any" | "off_days" | "work_days" | "before_day_shift";
  preferred_time: string;
  archived: boolean;
  done: number;
  streak: number;
  total: number;
  days: { day: Day; count: number }[];
};
export type Rule = { id: number; name: string; enabled: boolean; trigger: "created" | "completed" | "daily"; query: string; actions: { type: string; value?: unknown; title?: string; days?: number; project_id?: number }[]; last_run: string | null; runs: number };
export type ReviewStep = { id: string; items: { id: number; title: string; due?: string | null; project_id?: number | null; waiting_for?: string; progress?: number }[] };
export type TaskStats = { days: number; completed: number; per_day: { day: Day; count: number }[]; streak_days: number; estimate_ratio: number | null; time_by_project: { project_id: number | null; name: string; minutes: number }[]; open: number; overdue: number };
export type TrashItem = { kind: "task" | "project"; id: number; title: string; project_id?: number | null; deleted_at: string };
export type HistoryGroup = { group_id: string; summary: string; source: string; at: string; undone: boolean; changes: number };

export type PlanProposal = { kind: "task" | "habit"; task_id?: number; habit_id?: number; title: string; start: string; end: string; minutes: number; reason: string };
export type PlanResult = {
  first: Day;
  last: Day;
  proposals: PlanProposal[];
  warnings: { type: string; message: string; task_id?: number; day?: Day }[];
  days: { day: Day; working: boolean; shifts: string[]; after_night: boolean; heavy: boolean; capacity: number; free_minutes: number }[];
};
export type DaySummary = { day: Day; working: boolean; shifts: string[]; after_night: boolean; heavy: boolean; free_minutes: number; capacity: number; due_minutes: number; overloaded: boolean };

const B = "/api/tasks";

function params(q: TaskQuery): string {
  const out = new URLSearchParams();
  if (q.view) out.set("view", q.view);
  if (q.project !== undefined) out.set("project", String(q.project));
  if (q.query !== undefined) out.set("query", q.query);
  if (q.label !== undefined) out.set("label", q.label);
  if (q.closed) out.set("closed", "true");
  return out.toString();
}

export const useTaskOverview = () => useQuery({ queryKey: ["tasks", "overview"], queryFn: () => api<Overview>(`${B}/overview`), refetchInterval: 60_000 });
export const useTasks = (q: TaskQuery, enabled = true) =>
  useQuery({ queryKey: ["tasks", "list", q], queryFn: () => api<{ tasks: Task[]; today: Day }>(`${B}?${params(q)}`), placeholderData: (p) => p, enabled });
export const useTaskDetail = (id: number | null) => useQuery({ queryKey: ["tasks", "detail", id], queryFn: () => api<TaskDetail>(`${B}/${id}`), enabled: id !== null });
export const useSchedule = (projectId: number | null) =>
  useQuery({ queryKey: ["tasks", "schedule", projectId], queryFn: () => api<Schedule>(`${B}/projects/${projectId}/schedule`), enabled: projectId !== null });
export const useProjectReport = (projectId: number | null) =>
  useQuery({ queryKey: ["tasks", "report", projectId], queryFn: () => api<ProjectReport>(`${B}/projects/${projectId}/report`), enabled: projectId !== null });
export const useTemplates = () => useQuery({ queryKey: ["tasks", "templates"], queryFn: () => api<Template[]>(`${B}/templates`) });
export const useGoals = () => useQuery({ queryKey: ["tasks", "goals"], queryFn: () => api<Goal[]>(`${B}/goals`) });
export const useHabits = (archived = false) => useQuery({ queryKey: ["tasks", "habits", archived], queryFn: () => api<Habit[]>(`${B}/habits?archived=${archived}`) });
export const useRules = () => useQuery({ queryKey: ["tasks", "rules"], queryFn: () => api<Rule[]>(`${B}/rules`) });
export const useReview = () => useQuery({ queryKey: ["tasks", "review"], queryFn: () => api<{ completed_last_week: number; steps: ReviewStep[] }>(`${B}/review`) });

export type PeriodReport = {
  span: "week" | "month";
  start: string;
  end: string;
  previous_start: string;
  previous_end: string;
  tasks: {
    completed: number;
    spent_minutes: number;
    by_priority: Record<string, number>;
    open: number;
    overdue: number;
    quadrants: { do: number; plan: number; delegate: number; drop: number };
    top3: { day: string; titles: string[] }[];
  };
  shifts: { worked_minutes: number; shifts: number; nights: number; leave_days: number; sick_days: number; pay_gross: number; currency: string | null; leave: { name: string; remaining: number; unit: string }[] };
  calendar: { total_minutes: number; meeting_minutes: number; meetings: number };
  goals: { id: number; name: string; progress: number }[];
  habits: { id: number; name: string; done: number; target: number }[];
  heavy_days: { day: string; minutes: number }[];
  focus: { id: number; title: string; priority: number; due: string | null }[];
  suggestions: string[];
  compare: { completed: number; worked_minutes: number; meeting_minutes: number; pay_gross: number };
};

export const usePeriodReport = (span: "week" | "month", anchor: string) =>
  useQuery({ queryKey: ["tasks", "period", span, anchor], queryFn: () => api<PeriodReport>(`${B}/period?${new URLSearchParams({ span, anchor })}`) });
export const useTaskStats = (days = 30) => useQuery({ queryKey: ["tasks", "stats", days], queryFn: () => api<TaskStats>(`${B}/stats?days=${days}`) });
export const useTaskTrash = () => useQuery({ queryKey: ["tasks", "trash"], queryFn: () => api<TrashItem[]>(`${B}/trash`) });
export const useTaskHistory = () => useQuery({ queryKey: ["tasks", "history"], queryFn: () => api<HistoryGroup[]>(`${B}/history?limit=50`) });
export const useDaySummary = (day?: Day) => useQuery({ queryKey: ["tasks", "planner-day", day], queryFn: () => api<DaySummary>(`/api/planner/day${day ? `?day=${day}` : ""}`) });
export const usePlan = (days: number, enabled = true) =>
  useQuery({ queryKey: ["tasks", "plan", days], queryFn: () => api<PlanResult>("/api/planner/plan", { method: "POST", json: { days } }), enabled, staleTime: 30_000 });

export const taskApi = {
  create: (body: Partial<TaskInput>) => api<Task>(B, { method: "POST", json: body }),
  update: (id: number, body: Partial<TaskInput> & { completed?: boolean }) => api<Task>(`${B}/${id}`, { method: "PATCH", json: body }),
  remove: (id: number) => api(`${B}/${id}`, { method: "DELETE" }),
  complete: (id: number) => api<{ id: number; next_due: string | null; group_id: string; task: Task }>(`${B}/${id}/complete`, { method: "POST" }),
  cancel: (id: number) => api(`${B}/${id}/cancel`, { method: "POST" }),
  reopen: (id: number) => api<Task>(`${B}/${id}/reopen`, { method: "POST" }),
  skip: (id: number) => api<Task>(`${B}/${id}/skip`, { method: "POST" }),
  myDay: (id: number, on: boolean) => api<Task>(`${B}/${id}/my-day`, { method: "POST", json: { on } }),
  top3: (id: number, on: boolean) => api<Task>(`${B}/${id}/top3`, { method: "POST", json: { on } }),
  pinPriorities: (day: string, taskIds: number[]) => api<{ day: string; ids: number[] }>(`${B}/priorities/pin`, { method: "POST", json: { day, task_ids: taskIds } }),
  bulk: (ids: number[], data: Record<string, unknown>) => api<{ updated: number }>(`${B}/bulk`, { method: "POST", json: { ids, data } }),
  postponeOverdue: (day?: string) => api<{ moved: number }>(`${B}/postpone-overdue`, { method: "POST", json: { day } }),
  quick: (text: string, create = false, defaults: Partial<TaskInput> = {}) => api<QuickTaskPreview>(`${B}/quick`, { method: "POST", json: { text, create, defaults } }),
  addDependency: (id: number, dependsOn: number, kind = "FS", lag = 0) => api(`${B}/${id}/dependencies`, { method: "POST", json: { depends_on_id: dependsOn, kind, lag_days: lag } }),
  removeDependency: (depId: number) => api(`${B}/dependencies/${depId}`, { method: "DELETE" }),
  comment: (id: number, text: string) => api(`${B}/${id}/comments`, { method: "POST", json: { text } }),
  removeComment: (commentId: number) => api(`${B}/comments/${commentId}`, { method: "DELETE" }),
  startTimer: (id: number, kind: "timer" | "pomodoro" = "timer") => api(`${B}/${id}/timer/start`, { method: "POST", json: { kind } }),
  stopTimer: () => api(`${B}/timer/stop`, { method: "POST" }),
  addTime: (id: number, minutes: number) => api(`${B}/${id}/time`, { method: "POST", json: { minutes } }),
  restore: (id: number) => api(`${B}/trash/${id}/restore`, { method: "POST" }),
  undo: (groupId: string) => api(`${B}/history/${groupId}/undo`, { method: "POST" }),
  saveProject: (body: Partial<Project>, id?: number) => api<Project>(`${B}/projects${id ? `/${id}` : ""}`, { method: id ? "PATCH" : "POST", json: body }),
  removeProject: (id: number) => api(`${B}/projects/${id}`, { method: "DELETE" }),
  restoreProject: (id: number) => api(`${B}/projects/${id}/restore`, { method: "POST" }),
  saveSection: (projectId: number, name: string, id?: number) => api<Section>(id ? `${B}/sections/${id}` : `${B}/projects/${projectId}/sections`, { method: id ? "PATCH" : "POST", json: { name } }),
  removeSection: (id: number) => api(`${B}/sections/${id}`, { method: "DELETE" }),
  saveFilter: (body: Partial<SavedFilter>, id?: number) => api<SavedFilter>(`${B}/filters${id ? `/${id}` : ""}`, { method: id ? "PATCH" : "POST", json: body }),
  removeFilter: (id: number) => api(`${B}/filters/${id}`, { method: "DELETE" }),
  baseline: (projectId: number) => api(`${B}/projects/${projectId}/baseline`, { method: "POST" }),
  saveNote: (projectId: number, body: Partial<ProjectNote>, id?: number) => api(id ? `${B}/project-notes/${id}` : `${B}/projects/${projectId}/notes`, { method: id ? "PATCH" : "POST", json: body }),
  removeNote: (id: number) => api(`${B}/project-notes/${id}`, { method: "DELETE" }),
  projectTemplate: (projectId: number, name?: string) => api<Template>(`${B}/projects/${projectId}/template`, { method: "POST", json: { name } }),
  saveTemplate: (body: Partial<Template>, id?: number) => api<Template>(`${B}/templates${id ? `/${id}` : ""}`, { method: id ? "PATCH" : "POST", json: body }),
  removeTemplate: (id: number) => api(`${B}/templates/${id}`, { method: "DELETE" }),
  useTemplate: (id: number, body: { start?: string; name?: string; project_id?: number | null }) => api<{ project_id?: number; task_id?: number }>(`${B}/templates/${id}/use`, { method: "POST", json: body }),
  saveGoal: (body: Partial<Goal>, id?: number) => api<Goal>(`${B}/goals${id ? `/${id}` : ""}`, { method: id ? "PATCH" : "POST", json: body }),
  removeGoal: (id: number) => api(`${B}/goals/${id}`, { method: "DELETE" }),
  saveHabit: (body: Partial<Habit>, id?: number) => api<Habit>(`${B}/habits${id ? `/${id}` : ""}`, { method: id ? "PATCH" : "POST", json: body }),
  removeHabit: (id: number) => api(`${B}/habits/${id}`, { method: "DELETE" }),
  logHabit: (id: number, day: string, count: number) => api<Habit>(`${B}/habits/${id}/log`, { method: "POST", json: { day, count } }),
  saveRule: (body: Partial<Rule>, id?: number) => api<Rule>(`${B}/rules${id ? `/${id}` : ""}`, { method: id ? "PATCH" : "POST", json: body }),
  removeRule: (id: number) => api(`${B}/rules/${id}`, { method: "DELETE" }),
  importCsv: (text: string) => api<{ tasks: number }>(`${B}/import.csv`, { method: "POST", json: { text } }),
  importIcs: (text: string, projectId?: number | null) => api<{ tasks: number; skipped: number }>(`${B}/import.ics`, { method: "POST", json: { text, project_id: projectId ?? null } }),
  importJson: (data: unknown) => api<{ projects: number; tasks: number; skipped: number }>(`${B}/import.json`, { method: "POST", json: data }),
  importTodoist: (body: { token?: string; csv?: string; project?: string }) => api<{ projects?: number; tasks: number; skipped: number }>(`${B}/import/todoist`, { method: "POST", json: body }),
  plan: (body: { days?: number; task_ids?: number[]; first?: string; habits?: boolean }) => api<PlanResult>("/api/planner/plan", { method: "POST", json: body }),
  applyPlan: (proposals: PlanProposal[]) => api<{ events: number[] }>("/api/planner/apply", { method: "POST", json: { proposals } }),
  slots: (minutes: number, first?: string, last?: string) =>
    api<{ start: string; end: string; window_end: string; quality: string; working_day: boolean }[]>(`/api/planner/slots?${new URLSearchParams({ minutes: String(minutes), ...(first ? { first } : {}), ...(last ? { last } : {}) })}`),
};

/** Zapis z obsługą błędu; po nim odświeża zadania, pulpit, kalendarz (bloki planera) i powiadomienia. */
export function useTaskActions() {
  const client = useQueryClient();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run<R>(fn: () => Promise<R>): Promise<R | undefined> {
    setPending(true);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return undefined;
    } finally {
      setPending(false);
      await client.invalidateQueries({ queryKey: ["tasks"] });
      client.invalidateQueries({ queryKey: ["cal"] });
      client.invalidateQueries({ queryKey: ["notify"] });
    }
  }

  return { run, pending, error, setError };
}

// --- pomocnicze ------------------------------------------------------------------------------------

export const PRIORITY_COLORS: Record<number, string> = { 1: "#ef4444", 2: "#f59e0b", 3: "#3b82f6", 4: "#64748b" };

export function dueDay(task: Pick<Task, "due">): Day | null {
  return task.due ? task.due.slice(0, 10) : null;
}

/** „dziś”, „jutro”, „wczoraj”, „pt 17.10” i godzina; null bez terminu. */
export function dueLabel(due: string | null, today: Day, lang: "pl" | "en"): string | null {
  if (!due) return null;
  const day = due.slice(0, 10);
  const diff = diffDays(day, today);
  const words = lang === "pl" ? { 0: "dziś", 1: "jutro", [-1]: "wczoraj" } : { 0: "today", 1: "tomorrow", [-1]: "yesterday" };
  let text = (words as Record<number, string>)[diff];
  if (!text) {
    const date = new Date(`${day}T12:00:00Z`);
    const opts: Intl.DateTimeFormatOptions = diff > 0 && diff < 7 ? { weekday: "long", timeZone: "UTC" } : { day: "numeric", month: "short", timeZone: "UTC", ...(day.slice(0, 4) !== today.slice(0, 4) ? { year: "numeric" } : {}) };
    text = new Intl.DateTimeFormat(lang === "pl" ? "pl-PL" : "en-GB", opts).format(date);
  }
  return due.length > 10 ? `${text} ${due.slice(11, 16)}` : text;
}

export function minutesLabel(minutes: number | null | undefined): string {
  if (!minutes) return "";
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return h ? (m ? `${h} h ${m} min` : `${h} h`) : `${m} min`;
}

export type GroupBy = "none" | "project" | "due" | "priority" | "status" | "label";
export type SortBy = "manual" | "due" | "priority" | "title" | "created";

export function sortTasks(tasks: Task[], by: SortBy): Task[] {
  const out = [...tasks];
  const cmp: Record<SortBy, (a: Task, b: Task) => number> = {
    manual: (a, b) => a.sort_order - b.sort_order || a.id - b.id,
    due: (a, b) => (a.due ?? "9999").localeCompare(b.due ?? "9999") || a.priority - b.priority,
    priority: (a, b) => a.priority - b.priority || (a.due ?? "9999").localeCompare(b.due ?? "9999"),
    title: (a, b) => a.title.localeCompare(b.title),
    created: (a, b) => b.created_at.localeCompare(a.created_at),
  };
  return out.sort(cmp[by]);
}

/** Zadania w grupach (klucz, etykieta) w stałej kolejności. */
export function groupTasks(tasks: Task[], by: GroupBy, today: Day, labels: { project: (id: number | null) => string; status: (id: string) => string; due: (day: Day | null) => string }): { key: string; title: string; tasks: Task[] }[] {
  if (by === "none") return [{ key: "all", title: "", tasks }];
  const groups = new Map<string, { key: string; title: string; order: string; tasks: Task[] }>();
  const add = (key: string, title: string, order: string, task: Task) => {
    const group = groups.get(key) ?? { key, title, order, tasks: [] };
    group.tasks.push(task);
    groups.set(key, group);
  };
  for (const task of tasks) {
    if (by === "project") add(String(task.project_id ?? "inbox"), labels.project(task.project_id), String(task.project_id ?? 0).padStart(8, "0"), task);
    else if (by === "priority") add(`p${task.priority}`, `P${task.priority}`, String(task.priority), task);
    else if (by === "status") add(task.status, labels.status(task.status), task.status, task);
    else if (by === "label") {
      if (!task.labels.length) add("-", "—", "~", task);
      for (const label of task.labels) add(label, `@${label}`, label.toLowerCase(), task);
    } else {
      const day = dueDay(task);
      const key = !day ? "none" : day < today ? "overdue" : day;
      add(key, key === "overdue" ? labels.due("overdue" as Day) : labels.due(day), key === "none" ? "~" : key === "overdue" ? "0" : day!, task);
    }
  }
  return [...groups.values()].sort((a, b) => a.order.localeCompare(b.order));
}

export function projectPath(projects: Project[], id: number | null): string {
  if (id === null) return "";
  const byId = new Map(projects.map((p) => [p.id, p]));
  const names: string[] = [];
  let node = byId.get(id);
  while (node && names.length < 6) {
    names.unshift(node.name);
    node = node.parent_id ? byId.get(node.parent_id) : undefined;
  }
  return names.join(" / ");
}

export function weekDays(today: Day, count = 14): Day[] {
  return Array.from({ length: count }, (_, i) => addDays(today, i));
}
