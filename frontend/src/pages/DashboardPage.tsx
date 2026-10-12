import { Hourglass, Sparkles } from "lucide-react";
import { Link } from "react-router";

import { ActivityCard } from "../cards/ActivityCard";
import { AgendaCard } from "../cards/AgendaCard";
import { BriefingCard } from "../cards/BriefingCard";
import { CommitmentsCard } from "../cards/CommitmentsCard";
import { MyTasksCard, PlannerCard } from "../cards/MyTasksCard";
import { InboxCard } from "../cards/InboxCard";
import { NextMeetingCard } from "../cards/NextMeetingCard";
import { ShiftsCard } from "../cards/ShiftsCard";
import { SmartPlanningCard } from "../cards/SmartPlanningCard";
import { TasksCard } from "../cards/TasksCard";
import { ErrorBox, Loading } from "../components/States";
import { useT } from "../lib/i18n";
import { useDashboard } from "../lib/queries";
import { ShiftStatus } from "../components/ShiftChip";
import { addDays } from "../lib/days";
import { dayKey } from "../lib/format";
import { useCountdowns, useView } from "../lib/calendar";
import { useTaskOverview } from "../lib/tasks";
import { useAiActions, useAiLog, useBriefing, type AiAction, type AiLogEntry, type BriefingFacts } from "../lib/ai";
import { useCalendars, useSchedule } from "../lib/shifts";
import type { AgendaItem, CardId, Dashboard, Settings } from "../lib/types";
import { useNow } from "../lib/useNow";

/** Dzisiejsze zmiany z moich grafików jako pozycje „Dzisiejszego planu” (także nocka z wczoraj, która trwa do rana). */
function useTodayShifts(now: Date, tz: string): AgendaItem[] {
  const today = dayKey(now, tz);
  const calendars = useCalendars().data ?? [];
  const mine = calendars.filter((c) => c.owner === "me");
  const schedule = useSchedule(addDays(today, -1), today, mine.map((c) => c.id), mine.length > 0);
  if (!mine.length) return [];
  const names = new Map(mine.map((c) => [c.id, c.name]));
  return (schedule.data?.days ?? [])
    .flatMap((d) => d.shifts)
    .filter((s) => s.start && s.end && dayKey(s.end, tz) >= today && dayKey(s.start, tz) <= today)
    .map((s) => ({ start: new Date(s.start!).toISOString(), end: new Date(s.end!).toISOString(), title: `${s.icon ? `${s.icon} ` : ""}${s.name}`, subtitle: names.get(s.calendar_id) ?? "", color: s.color }));
}

/** Dzisiejsze wydarzenia z kalendarza (z godzinami) do „Dzisiejszego planu”. */
function useTodayEvents(now: Date, tz: string): AgendaItem[] {
  const today = dayKey(now, tz);
  const view = useView(today, addDays(today, 1));
  return (view.data?.events ?? [])
    .filter((o) => !o.all_day)
    .map((o) => ({ start: new Date(o.start).toISOString(), end: new Date(o.end).toISOString(), title: o.summary, subtitle: o.location, color: o.color, video: /meet\.google|zoom\.us|teams\.microsoft/.test(o.url + o.description) ? o.url : undefined }));
}

/** Wpisy dziennika AI i propozycje czekające na zatwierdzenie jako „Aktywność asystenta”. */
function activityItems(log: AiLogEntry[], pending: AiAction[], categoryLabel: (a: AiAction) => string): Dashboard["activity"] {
  const waiting = pending.map((a) => ({ time: a.created_at, title: a.preview.split("\n")[0], detail: categoryLabel(a), kind: "proposal", needs_review: true }));
  const done = log.filter((e) => e.kind !== "proposal").map((e) => ({ time: e.at, title: e.title, detail: e.kind === "chat" ? e.detail.split("\n")[0] : e.detail, kind: e.kind }));
  return [...waiting, ...done].slice(0, 8);
}

/** Liczby do karty briefingu z prawdziwego dnia (poczta i follow-upy dojdą w etapie 6). */
function realBriefing(facts: BriefingFacts, text: string): Dashboard["briefing"] {
  const total = facts.tasks + facts.done_today;
  return { priorities: facts.top3.length, meetings: facts.meetings, follow_ups: 0, new_messages: 0, progress: total ? facts.done_today / total : 0, message: text };
}

/** Odliczanie z kalendarza („Urlop · za 12 dni”) dla wydarzeń z włączoną opcją odliczania. */
function CountdownChips() {
  const t = useT();
  const items = useCountdowns().data ?? [];
  if (!items.length) return null;
  return (
    <div className="mt-2 flex flex-wrap gap-1.5" data-testid="countdowns">
      {items.slice(0, 3).map((c) => (
        <span key={c.id} className="chip gap-1 border-line text-text-dim normal-case">
          <Hourglass className="h-3 w-3" /> {c.summary} · {c.days === 0 ? t("common.today") : t("cal.inDays", { n: c.days })}
        </span>
      ))}
    </div>
  );
}

export function DashboardPage({ settings }: { settings: Settings }) {
  const t = useT();
  const dashboard = useDashboard();
  const now = useNow(30_000);
  const tz = settings["location.timezone"];
  const shiftsToday = useTodayShifts(now, tz);
  const calendarToday = useTodayEvents(now, tz);
  const taskOverview = useTaskOverview().data;
  // Pulpit przechodzi na prawdziwe zadania, gdy masz już jakieś zadanie albo projekt (wcześniej: przykład z mockupu).
  const hasTasks = Boolean(taskOverview && (taskOverview.projects.length > 0 || Object.values(taskOverview.counts).some((n) => n > 0)));
  const myCalendars = (useCalendars().data ?? []).some((c) => c.owner === "me");
  // Briefing z prawdziwego dnia, gdy masz już grafik, zadania albo wydarzenia; wcześniej tekst z mockupu.
  const hasRealDay = hasTasks || myCalendars || calendarToday.length > 0;
  const briefing = useBriefing().data;
  const aiLog = useAiLog(10).data ?? [];
  const pending = useAiActions("pending").data ?? [];

  if (dashboard.isPending) return <Loading />;
  if (dashboard.isError) return <ErrorBox onRetry={() => dashboard.refetch()} />;
  const data = dashboard.data;
  const briefingData = hasRealDay && briefing ? realBriefing(briefing.facts, briefing.text) : data.briefing;

  const render: Record<CardId, (d: Dashboard) => React.ReactNode> = {
    briefing: (d) => (
      <BriefingCard
        data={hasRealDay && briefing ? realBriefing(briefing.facts, briefing.text) : d.briefing}
        name={settings["profile.name"]}
        now={now}
        tz={tz}
        shift={
          <>
            <ShiftStatus className="mt-2 text-[13.5px]" tz={tz} now={now} />
            <CountdownChips />
          </>
        }
      />
    ),
    agenda: (d) => (
      // Prawdziwe wydarzenia i zmiany; przykładowe pozycje tylko, dopóki nie masz nic swojego.
      <AgendaCard items={(calendarToday.length || shiftsToday.length ? [...shiftsToday, ...calendarToday] : d.agenda).sort((a, b) => Date.parse(a.start) - Date.parse(b.start))} now={now} tz={tz} />
    ),
    tasks: (d) => (hasTasks && taskOverview ? <MyTasksCard today={taskOverview.today} /> : <TasksCard tasks={d.tasks} now={now} tz={tz} />),
    inbox: (d) => <InboxCard inbox={d.inbox} now={now} tz={tz} />,
    next_meeting: (d) => <NextMeetingCard meeting={d.next_meeting} now={now} tz={tz} />,
    commitments: (d) => <CommitmentsCard data={d.commitments} now={now} tz={tz} />,
    smart_planning: (d) => (hasTasks ? <PlannerCard tz={tz} /> : <SmartPlanningCard data={d.smart_planning} tz={tz} />),
    shifts: () => <ShiftsCard now={now} tz={tz} />,
    activity: (d) => <ActivityCard items={aiLog.length || pending.length ? activityItems(aiLog, pending, (a) => t(`ai.cat.${a.category}`)) : d.activity} now={now} tz={tz} />,
  };

  return (
    <div className="px-4 pb-24 md:px-6 md:pb-6">
      <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:gap-6">
        <div className="lg:w-[32%]">
          <h1 className="font-display text-[28px] font-light tracking-[0.14em] uppercase md:text-[38px]">{t("hero.title")}</h1>
          <p className="text-[15px] text-text-dim md:text-[17px]">{t("hero.subtitle")}</p>
        </div>
        <Link to="/asystent" className="glass glass-hover flex flex-1 items-center gap-4 px-5 py-3.5 lg:max-w-[560px]" data-testid="assistant-bubble" title={t("ai.bubble.open")}>
          <Sparkles className="h-6 w-6 shrink-0 text-glow" />
          <p className="text-[14.5px] leading-snug">„{briefingData.message}”</p>
          {pending.length > 0 && <span className="chip ml-auto shrink-0 border-warm/50 text-warm normal-case">{t("ai.card.pending", { n: pending.length })}</span>}
        </Link>
        <p className="hidden text-right text-[11.5px] leading-snug tracking-[0.12em] text-text-dim uppercase xl:ml-auto xl:block xl:max-w-[220px]">{t("hero.motto")}</p>
      </div>
      {data.demo && <p className="mb-3 text-[12px] text-warm/90">{t("demo.banner")}</p>}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3" data-testid="dashboard-grid">
        {settings["dashboard.cards"]
          .filter((card) => card.visible)
          .map((card) => (
            <div key={card.id} className="flex min-h-0 [&>section]:flex-1">
              {render[card.id](data)}
            </div>
          ))}
      </div>
    </div>
  );
}
