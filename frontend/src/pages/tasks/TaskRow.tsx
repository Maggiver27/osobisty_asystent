import { AlarmClock, BatteryLow, Check, Flag, GitBranch, ListChecks, Lock, Repeat, Star, Sun, Timer, Zap } from "lucide-react";

import type { Day } from "../../lib/days";
import { useLang, useT } from "../../lib/i18n";
import { dueLabel, minutesLabel, PRIORITY_COLORS, type Project, type Task } from "../../lib/tasks";

type Props = {
  task: Task;
  today: Day;
  projects?: Map<number, Project>;
  showProject?: boolean;
  selected?: boolean;
  selecting?: boolean;
  onSelect?: (on: boolean) => void;
  onOpen: (task: Task) => void;
  onToggle: (task: Task) => void;
  onStar?: (task: Task) => void;
  depth?: number;
  draggable?: boolean;
};

/** Kółko do odhaczania w kolorze priorytetu (P1 czerwone … P4 szare). */
export function CheckCircle({ task, onToggle, size = 20 }: { task: Pick<Task, "completed" | "priority" | "title">; onToggle: () => void; size?: number }) {
  const t = useT();
  const color = PRIORITY_COLORS[task.priority];
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={task.completed}
      aria-label={`${task.completed ? t("t.reopen") : t("t.complete")}: ${task.title}`}
      onClick={(e) => {
        e.stopPropagation();
        onToggle();
      }}
      className="group flex shrink-0 items-center justify-center rounded-full border-2 transition"
      style={{ width: size, height: size, borderColor: color, background: task.completed ? color : `${color}14` }}
    >
      <Check className={`h-3 w-3 ${task.completed ? "text-white" : "opacity-0 group-hover:opacity-70"}`} style={{ color: task.completed ? "#fff" : color }} strokeWidth={3} />
    </button>
  );
}

export function TaskRow({ task, today, projects, showProject, selected, selecting, onSelect, onOpen, onToggle, onStar, depth = 0, draggable }: Props) {
  const t = useT();
  const lang = useLang();
  const due = dueLabel(task.due, today, lang);
  const project = task.project_id !== null ? projects?.get(task.project_id) : undefined;
  const isTop3 = task.top3 === today;
  const chips: React.ReactNode[] = [];
  if (due) {
    chips.push(
      <span key="due" className={`inline-flex items-center gap-1 ${task.overdue ? "text-hot" : task.due!.slice(0, 10) === today ? "text-ok" : "text-text-dim"}`}>
        <AlarmClock className="h-3 w-3" />
        {due}
      </span>,
    );
  }
  if (task.deadline) {
    chips.push(
      <span key="deadline" className={`inline-flex items-center gap-1 ${task.deadline < today ? "text-hot" : "text-warm"}`}>
        <Flag className="h-3 w-3" />
        {dueLabel(task.deadline, today, lang)}
      </span>,
    );
  }
  if (task.recurring) chips.push(<Repeat key="rep" className="h-3 w-3 text-text-dim" aria-label={t("t.recurring")} />);
  if (task.blocked) chips.push(<span key="blocked" className="inline-flex items-center gap-1 text-warm"><Lock className="h-3 w-3" />{t("t.blocked")}</span>);
  if (task.subtasks_total) chips.push(<span key="sub" className="inline-flex items-center gap-1 text-text-dim"><GitBranch className="h-3 w-3" />{task.subtasks_done}/{task.subtasks_total}</span>);
  if (task.checklist.length) chips.push(<span key="cl" className="inline-flex items-center gap-1 text-text-dim"><ListChecks className="h-3 w-3" />{task.checklist_done}/{task.checklist.length}</span>);
  if (task.estimate_minutes) chips.push(<span key="est" className="inline-flex items-center gap-1 text-text-dim"><Timer className="h-3 w-3" />{minutesLabel(task.estimate_minutes)}</span>);
  if (task.energy) chips.push(task.energy === "high" ? <Zap key="en" className="h-3 w-3 text-warm" aria-label={t("t.energy.high")} /> : <BatteryLow key="en" className="h-3 w-3 text-glow" aria-label={t("t.energy.low")} />);
  if (task.waiting_for) chips.push(<span key="wait" className="text-text-dim">⏳ {task.waiting_for}</span>);
  for (const label of task.labels) chips.push(<span key={`l-${label}`} className="text-violet">@{label}</span>);
  if (showProject && project) {
    chips.push(
      <span key="proj" className="inline-flex items-center gap-1 text-text-dim">
        <span className="h-2 w-2 rounded-full" style={{ background: project.color }} />
        {project.name}
      </span>,
    );
  }

  return (
    <div
      role="listitem"
      data-testid="task-row"
      draggable={draggable}
      onDragStart={(e) => e.dataTransfer.setData("text/task", String(task.id))}
      onClick={() => (selecting ? onSelect?.(!selected) : onOpen(task))}
      className={`group flex cursor-pointer items-start gap-2.5 rounded-lg px-2 py-2 hover:bg-white/[0.04] ${selected ? "bg-accent/15" : ""}`}
      style={{ paddingLeft: 8 + depth * 22 }}
    >
      {selecting ? (
        <input type="checkbox" className="mt-0.5 h-4 w-4" checked={Boolean(selected)} onChange={(e) => onSelect?.(e.target.checked)} onClick={(e) => e.stopPropagation()} aria-label={t("t.select")} />
      ) : (
        <span className="mt-0.5">
          <CheckCircle task={task} onToggle={() => onToggle(task)} />
        </span>
      )}
      <div className="min-w-0 flex-1">
        <div className={`truncate text-[14px] ${task.completed ? "text-text-dim line-through" : ""}`} style={task.color ? { color: task.color } : undefined}>
          {task.milestone && "◆ "}
          {task.title}
        </div>
        {chips.length > 0 && <div className="mt-0.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11.5px]">{chips}</div>}
      </div>
      {task.my_day === today && !isTop3 && <Sun className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warm" aria-label={t("t.myDay")} />}
      {onStar && (
        <button
          type="button"
          aria-label={t("t.top3")}
          aria-pressed={isTop3}
          title={t("t.top3")}
          onClick={(e) => {
            e.stopPropagation();
            onStar(task);
          }}
          className={`mt-0.5 shrink-0 ${isTop3 ? "text-warm" : "text-text-mute opacity-0 group-hover:opacity-100 focus:opacity-100"}`}
        >
          <Star className="h-4 w-4" fill={isTop3 ? "currentColor" : "none"} />
        </button>
      )}
    </div>
  );
}
