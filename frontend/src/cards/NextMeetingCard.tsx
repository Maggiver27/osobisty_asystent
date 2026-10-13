import { CalendarCheck, EllipsisVertical, FileText, MonitorPlay, Users, Video } from "lucide-react";
import { useState } from "react";

import { Card } from "../components/Card";
import { countdown, durationLabel, formatTime } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import type { Dashboard } from "../lib/types";

type Tab = "agenda" | "participants" | "files" | "notes";
const PLATFORM: Record<string, string> = { meet: "Google Meet", zoom: "Zoom", teams: "Microsoft Teams" };

export function NextMeetingCard({ meeting, now, tz }: { meeting: Dashboard["next_meeting"]; now: Date; tz: string }) {
  const t = useT();
  const lang = useLang();
  const [tab, setTab] = useState<Tab>("agenda");
  if (!meeting) {
    return (
      <Card title={t("meeting.title")} icon={CalendarCheck} testId="card-next-meeting">
        <p className="text-sm text-text-dim">{t("meeting.none")}</p>
      </Card>
    );
  }
  const left = countdown(meeting.start, now, lang);
  const shown = meeting.participants.slice(0, 2).join(", ");
  const more = meeting.participants.length - 2;
  const tabs: { id: Tab; label: string }[] = [
    { id: "agenda", label: t("meeting.agenda") },
    { id: "participants", label: `${t("meeting.participants")} (${meeting.participants.length})` },
    { id: "files", label: `${t("meeting.files")} (${meeting.files})` },
    { id: "notes", label: t("meeting.notes") },
  ];
  return (
    <Card
      title={t("meeting.title")}
      icon={CalendarCheck}
      testId="card-next-meeting"
      actions={left ? <span className="chip border-accent/50 bg-accent/20 text-[#9cc9ff] normal-case">{left}</span> : null}
    >
      <div className="flex items-start gap-3">
        <span className="mt-1 h-12 w-[3px] shrink-0 rounded-full bg-glow" />
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-[20px] font-medium">{meeting.title}</h3>
          <p className="text-[13px] text-text-dim">
            {formatTime(meeting.start, tz, lang)} – {formatTime(meeting.end, tz, lang)} ({durationLabel(meeting.start, meeting.end, lang)})
          </p>
        </div>
        {meeting.join_url && (
          <a href={meeting.join_url} target="_blank" rel="noreferrer noopener" className="btn-primary px-5" data-testid="join">
            <Video className="h-4 w-4" /> {t("meeting.join")}
          </a>
        )}
        <EllipsisVertical className="mt-2 h-4 w-4 text-text-mute" />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-[12.5px] text-text-dim">
        <span className="flex items-center gap-1.5">
          <MonitorPlay className="h-4 w-4" /> {PLATFORM[meeting.platform] ?? (meeting.location || t("meeting.inPerson"))}
        </span>
        <span className="flex items-center gap-1.5">
          <Users className="h-4 w-4" /> {shown}
          {more > 0 ? ` +${more}` : ""}
        </span>
      </div>
      {meeting.description && <p className="mt-2.5 line-clamp-3 text-[13px] leading-snug text-text-dim">{meeting.description}</p>}
      <div className="mt-3 grid grid-cols-4 gap-1 rounded-lg border border-line p-1" role="tablist">
        {tabs.map(({ id, label }) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)} className={`tab truncate ${tab === id ? "tab-active" : ""}`}>
            {label}
          </button>
        ))}
      </div>
      <div className="mt-2 min-h-0 overflow-y-auto">
        {tab === "agenda" && meeting.agenda.length === 0 && <p className="py-3 text-[13px] text-text-dim">{t("meeting.agenda.empty")}</p>}
        {tab === "agenda" && meeting.agenda.length > 0 && (
          <ol className="divide-y divide-line/60">
            {meeting.agenda.map((point, i) => (
              <li key={`${i}-${point.title}`} className="flex items-center gap-3 py-2 text-[13.5px]">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-line text-[12px] text-text-dim">{i + 1}</span>
                <span className="flex-1 truncate">{point.title}</span>
                {point.minutes != null && <span className="text-[12.5px] text-text-dim">{point.minutes} min</span>}
              </li>
            ))}
          </ol>
        )}
        {tab === "participants" && (
          <ul className="flex flex-wrap gap-2 py-2">
            {meeting.participants.map((p) => (
              <li key={p} className="rounded-full border border-line px-3 py-1 text-[12.5px]">
                {p}
              </li>
            ))}
          </ul>
        )}
        {tab === "files" && (
          <p className="flex items-center gap-2 py-3 text-[13px] text-text-dim">
            <FileText className="h-4 w-4" /> {t("meeting.files.count", { count: meeting.files })}
          </p>
        )}
        {tab === "notes" && !meeting.notes && !(meeting.decisions && meeting.decisions.length) && <p className="py-3 text-[13px] text-text-dim">{t("meeting.notes.empty")}</p>}
        {tab === "notes" && (meeting.notes || (meeting.decisions && meeting.decisions.length > 0)) && (
          <div className="space-y-2 py-2 text-[13px]">
            {meeting.notes && <p className="whitespace-pre-wrap text-text-dim">{meeting.notes}</p>}
            {meeting.decisions && meeting.decisions.length > 0 && (
              <>
                <p className="text-[12px] text-text-mute">{t("meeting.decisions")}</p>
                <ul className="space-y-1">
                  {meeting.decisions.map((item) => (
                    <li key={item.text} className="truncate">
                      {item.text}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
        )}
      </div>
    </Card>
  );
}
