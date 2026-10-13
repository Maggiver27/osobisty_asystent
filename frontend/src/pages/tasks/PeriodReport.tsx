import { useState } from "react";

import { Choice, ErrorText } from "../../components/Form";
import { Loading } from "../../components/States";
import { addDays, addMonths } from "../../lib/days";
import { dayKey } from "../../lib/format";
import { useT, type TranslationKey } from "../../lib/i18n";
import { minutesLabel, taskApi, usePeriodReport, useTaskActions } from "../../lib/tasks";
import { useNow } from "../../lib/useNow";

const SUGGESTIONS = ["overdue", "meetings", "heavy", "top3", "goals"] as const;

export function PeriodReport({ tz, onOpen }: { tz: string; onOpen: (id: number) => void }) {
  const t = useT();
  const now = useNow(60_000);
  const today = dayKey(now, tz);
  const [span, setSpan] = useState<"week" | "month">("week");
  const [anchor, setAnchor] = useState(today);
  const [pinned, setPinned] = useState(false);
  const report = usePeriodReport(span, anchor);
  const actions = useTaskActions();
  if (report.isPending || !report.data) return <Loading />;
  const data = report.data;
  const shift = (dir: number) => setAnchor(span === "week" ? addDays(anchor, dir * 7) : addMonths(anchor, dir));
  const cards: [string, string][] = [
    [t("t.period.completed"), `${data.tasks.completed} (${data.compare.completed >= 0 ? "+" : ""}${data.compare.completed})`],
    [t("t.period.open"), String(data.tasks.open)],
    [t("t.period.overdue"), String(data.tasks.overdue)],
    [t("t.period.work"), minutesLabel(data.shifts.worked_minutes)],
    [t("t.period.meetings"), `${data.calendar.meetings} · ${minutesLabel(data.calendar.meeting_minutes)}`],
    [t("t.period.tasksTime"), minutesLabel(data.tasks.spent_minutes)],
  ];
  return (
    <section className="space-y-3" data-testid="period-report">
      <div className="flex flex-wrap items-center gap-2">
        <Choice
          value={span}
          onChange={(value) => {
            setSpan(value as "week" | "month");
            setAnchor(today);
          }}
          options={[
            { id: "week", label: t("t.period.week") },
            { id: "month", label: t("t.period.month") },
          ]}
        />
        <button type="button" className="btn-ghost px-2.5 py-1 text-[12px]" onClick={() => shift(-1)} aria-label={t("cal.prev")}>
          ‹
        </button>
        <span className="text-[13px] text-text-dim">
          {data.start} – {data.end}
        </span>
        <button type="button" className="btn-ghost px-2.5 py-1 text-[12px]" onClick={() => shift(1)} aria-label={t("cal.next")}>
          ›
        </button>
        <a className="btn-ghost ml-auto px-2.5 py-1 text-[12px]" href={`/api/tasks/period.pdf?span=${span}&anchor=${anchor}`}>
          {t("t.period.pdf")}
        </a>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        {cards.map(([label, value]) => (
          <div key={label} className="glass p-3">
            <div className="text-[12px] text-text-dim">{label}</div>
            <div className="font-display text-[22px] font-light tabular-nums">{value}</div>
          </div>
        ))}
      </div>
      <div className="glass space-y-1 p-3 text-[13px]">
        <div className="flex justify-between gap-3">
          <span className="text-text-dim">{t("t.period.pay")}</span>
          <span>
            {data.shifts.pay_gross} {data.shifts.currency ?? ""}{" "}
            <span className="text-text-dim">
              ({data.compare.pay_gross >= 0 ? "+" : ""}
              {data.compare.pay_gross} {t("t.period.vs")})
            </span>
          </span>
        </div>
        <div className="flex justify-between gap-3">
          <span className="text-text-dim">{t("t.period.leave")}</span>
          <span>
            {data.shifts.leave_days}
            {data.shifts.leave[0] ? ` · ${t("t.period.leaveLeft", { n: data.shifts.leave[0].remaining, unit: data.shifts.leave[0].unit })}` : ""}
          </span>
        </div>
        <div className="flex justify-between gap-3">
          <span className="text-text-dim">{t("t.period.quadrants")}</span>
          <span>
            {data.tasks.quadrants.do}/{data.tasks.quadrants.plan}/{data.tasks.quadrants.delegate}/{data.tasks.quadrants.drop}
          </span>
        </div>
      </div>
      {data.suggestions.length > 0 && (
        <ul className="space-y-1 text-[13px] text-text-dim">
          {data.suggestions.filter((code): code is (typeof SUGGESTIONS)[number] => (SUGGESTIONS as readonly string[]).includes(code)).map((code) => (
            <li key={code}>{t(`t.period.suggest.${code}` as TranslationKey)}</li>
          ))}
        </ul>
      )}
      {data.goals.length > 0 && (
        <section className="glass p-3">
          <h3 className="card-title mb-1.5">{t("t.period.goals")}</h3>
          {data.goals.map((goal) => (
            <div key={goal.id} className="flex justify-between text-[13px]">
              <span className="truncate">{goal.name}</span>
              <span className="text-text-dim">{Math.round(goal.progress * 100)}%</span>
            </div>
          ))}
        </section>
      )}
      {data.habits.length > 0 && (
        <section className="glass p-3">
          <h3 className="card-title mb-1.5">{t("t.period.habits")}</h3>
          {data.habits.map((habit) => (
            <div key={habit.id} className="flex justify-between text-[13px]">
              <span>{habit.name}</span>
              <span className="text-text-dim">
                {habit.done}/{habit.target}
              </span>
            </div>
          ))}
        </section>
      )}
      {data.heavy_days.length > 0 && (
        <p className="text-[13px] text-text-dim">
          {t("t.period.heavy")}: {data.heavy_days.map((day) => day.day).join(", ")}
        </p>
      )}
      <ErrorText>{actions.error}</ErrorText>
      <section className="glass p-3">
        <div className="mb-1.5 flex items-center gap-2">
          <h3 className="card-title flex-1">{t("t.period.focus")}</h3>
          <button
            type="button"
            className="btn-ghost px-2.5 py-1 text-[12px]"
            disabled={!data.focus.length || actions.pending}
            onClick={async () => {
              const result = await actions.run(() => taskApi.pinPriorities(today, data.focus.map((item) => item.id)));
              if (result) setPinned(true);
            }}
          >
            {pinned ? t("t.period.pinned") : t("t.period.pin")}
          </button>
        </div>
        {data.focus.length === 0 && <p className="text-[12.5px] text-text-mute">{t("t.review.empty")}</p>}
        <ul>
          {data.focus.map((item) => (
            <li key={item.id}>
              <button type="button" className="flex w-full items-center gap-2 rounded px-1.5 py-1 text-left text-[13px] hover:bg-white/5" onClick={() => onOpen(item.id)}>
                <span className="text-[11px] text-text-dim">P{item.priority}</span>
                <span className="flex-1 truncate">{item.title}</span>
              </button>
            </li>
          ))}
        </ul>
      </section>
    </section>
  );
}
