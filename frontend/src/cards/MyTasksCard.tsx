import { CircleCheck, ListChecks, Plus, Sparkles, Star } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { Card, LinkAction } from "../components/Card";
import { formatTime } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import { dueLabel, taskApi, usePlan, useTaskActions, useTasks, type Task } from "../lib/tasks";
import { CheckCircle } from "../pages/tasks/TaskRow";

/** Karta „Zadania i priorytety” z prawdziwymi zadaniami: najpierw 3 najważniejsze, potem reszta na dziś. */
export function MyTasksCard({ today }: { today: string }) {
  const t = useT();
  const lang = useLang();
  const navigate = useNavigate();
  const actions = useTaskActions();
  const list = useTasks({ view: "today" }).data?.tasks ?? [];
  const mine = useTasks({ view: "my_day" }).data?.tasks ?? [];
  const merged = new Map<number, Task>();
  for (const task of [...mine, ...list]) merged.set(task.id, task);
  const tasks = [...merged.values()].sort((a, b) => Number(b.top3 === today) - Number(a.top3 === today) || a.priority - b.priority || (a.due ?? "9").localeCompare(b.due ?? "9"));
  return (
    <Card
      title={t("tasks.title")}
      icon={ListChecks}
      testId="card-tasks"
      actions={
        <div className="flex items-center gap-2">
          <LinkAction label={t("tasks.all")} onClick={() => navigate("/zadania?v=today")} />
          <button type="button" className="icon-btn" aria-label={t("t.dashboard.add")} onClick={() => navigate("/zadania?v=today")}>
            <Plus className="h-4 w-4" />
          </button>
        </div>
      }
    >
      {tasks.length === 0 && <p className="text-sm text-text-dim">{t("t.dashboard.empty")}</p>}
      <ul className="space-y-1 overflow-y-auto" data-testid="dashboard-tasks">
        {tasks.slice(0, 8).map((task) => (
          <li key={task.id} className="flex items-center gap-3 py-1">
            <CheckCircle task={task} onToggle={() => actions.run<unknown>(() => (task.completed ? taskApi.reopen(task.id) : taskApi.complete(task.id)))} />
            <button type="button" className="min-w-0 flex-1 text-left" onClick={() => navigate(`/zadania?v=today&t=${task.id}`)}>
              <div className={`truncate text-[14px] ${task.completed ? "text-text-dim line-through" : "font-medium"}`}>{task.title}</div>
              <div className={`truncate text-[12px] ${task.overdue ? "text-hot" : "text-text-dim"}`}>
                P{task.priority}
                {task.due ? ` · ${dueLabel(task.due, today, lang)}` : ""}
                {task.labels.length ? ` · ${task.labels.map((l) => `@${l}`).join(" ")}` : ""}
              </div>
            </button>
            {task.top3 === today && <Star className="h-4 w-4 shrink-0 text-warm" fill="currentColor" aria-label={t("t.top3")} />}
          </li>
        ))}
      </ul>
    </Card>
  );
}

/** „Inteligentne planowanie” z planera: propozycje na dziś i „Zastosuj” (bloki w kalendarzu). */
export function PlannerCard({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const navigate = useNavigate();
  const plan = usePlan(1);
  const actions = useTaskActions();
  const [done, setDone] = useState<string | null>(null);
  const proposals = plan.data?.proposals ?? [];
  return (
    <Card title={t("planning.title")} icon={Sparkles} testId="card-planning">
      {proposals.length === 0 ? (
        <p className="text-[13px] text-text-dim">{t("t.planner.none")}</p>
      ) : (
        <>
          <p className="mb-1.5 text-[13.5px]">{t("t.dashboard.planner")}:</p>
          <ul className="space-y-1">
            {proposals.slice(0, 4).map((p) => (
              <li key={`${p.kind}-${p.task_id ?? p.habit_id}-${p.start}`} className="flex items-start gap-2 text-[12.5px] text-text-dim" title={p.reason}>
                <CircleCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ok" />
                <span>
                  <span className="text-text tabular-nums">
                    {formatTime(p.start, tz, lang)}–{formatTime(p.end, tz, lang)}
                  </span>{" "}
                  {p.title}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      {plan.data?.warnings.slice(0, 2).map((w, i) => (
        <p key={i} className="mt-1 text-[12px] text-warm">
          {w.message}
        </p>
      ))}
      <div className="mt-3 flex flex-wrap gap-2">
        <button
          type="button"
          className="btn-primary"
          disabled={!proposals.length || actions.pending}
          onClick={async () => {
            const applied = await actions.run(() => taskApi.applyPlan(proposals));
            if (applied) setDone(t("t.planner.applied", { n: applied.events.length }));
          }}
        >
          {t("planning.apply", { count: proposals.length })}
        </button>
        <button type="button" className="btn-ghost" onClick={() => navigate("/zadania?s=planner")}>
          {t("planning.details")}
        </button>
      </div>
      {done && <p className="mt-2 text-[12px] text-ok">{done}</p>}
      {actions.error && <p className="mt-2 text-[12px] text-hot">{actions.error}</p>}
    </Card>
  );
}
