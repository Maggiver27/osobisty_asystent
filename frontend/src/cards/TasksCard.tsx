import { Check, EllipsisVertical, ListChecks, Plus } from "lucide-react";

import { Card, LinkAction } from "../components/Card";
import { relativeDay } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import type { TaskItem } from "../lib/types";

const STATUS_STYLE: Record<TaskItem["status"], string> = {
  due_today: "border-hot/70 text-hot",
  in_progress: "border-accent/70 text-[#7cb6ff]",
  done: "border-ok/70 text-ok",
  not_started: "border-text-mute/70 text-text-dim",
};

const PRIORITY_BAR: Record<TaskItem["priority"], string> = { high: "bg-hot", normal: "bg-accent", low: "bg-text-mute" };
const PRIORITY_TEXT: Record<TaskItem["priority"], string> = { high: "text-hot", normal: "text-text-dim", low: "text-text-dim" };

export function TasksCard({ tasks, now, tz }: { tasks: TaskItem[]; now: Date; tz: string }) {
  const t = useT();
  const lang = useLang();
  return (
    <Card
      title={t("tasks.title")}
      icon={ListChecks}
      testId="card-tasks"
      actions={
        <div className="flex items-center gap-2">
          <LinkAction label={t("tasks.all")} />
          <button type="button" className="icon-btn" aria-label={t("common.add")}>
            <Plus className="h-4 w-4" />
          </button>
        </div>
      }
    >
      <ul className="space-y-1.5 overflow-y-auto">
        {tasks.map((task) => {
          const done = task.status === "done";
          return (
            <li key={task.title} className="flex items-center gap-3 py-1">
              <span
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${done ? "border-ok bg-ok text-ink-900" : "border-text-mute"}`}
                aria-hidden
              >
                {done && <Check className="h-3.5 w-3.5" strokeWidth={3} />}
              </span>
              <span className={`h-8 w-[3px] shrink-0 rounded-full ${PRIORITY_BAR[task.priority]}`} />
              <div className="min-w-0 flex-1">
                <div className={`truncate text-[14px] ${done ? "text-text-dim line-through" : "font-medium"}`}>{task.title}</div>
                <div className="truncate text-[12px] text-text-dim">
                  {done ? (
                    <>
                      {t("tasks.completed")} · {relativeDay(task.due, now, tz, lang, true)}
                    </>
                  ) : (
                    <>
                      <span className={PRIORITY_TEXT[task.priority]}>{t(`tasks.${task.priority}`)}</span> · {t("tasks.due")}: {relativeDay(task.due, now, tz, lang, true)}
                    </>
                  )}
                </div>
              </div>
              <span className={`chip ${STATUS_STYLE[task.status]}`}>{t(`tasks.status.${task.status}`)}</span>
              <EllipsisVertical className="h-4 w-4 shrink-0 text-text-mute" />
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
