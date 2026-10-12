import { Inbox, Paperclip, Plus, Star } from "lucide-react";
import { useState } from "react";

import { Card, LinkAction } from "../components/Card";
import { dayOffset, formatTime, relativeDay } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import type { Dashboard } from "../lib/types";

type Tab = "important" | "others" | "drafts";

export function InboxCard({ inbox, now, tz }: { inbox: Dashboard["inbox"]; now: Date; tz: string }) {
  const t = useT();
  const lang = useLang();
  const [tab, setTab] = useState<Tab>("important");
  const tabs: { id: Tab; label: string; count?: number }[] = [
    { id: "important", label: t("inbox.important"), count: inbox.counts.important },
    { id: "others", label: t("inbox.others") },
    { id: "drafts", label: t("inbox.drafts"), count: inbox.counts.drafts },
  ];
  return (
    <Card
      title={t("inbox.title")}
      icon={Inbox}
      testId="card-inbox"
      actions={
        <div className="flex items-center gap-2">
          <LinkAction label={t("inbox.open")} />
          <button type="button" className="icon-btn" aria-label={t("common.add")}>
            <Plus className="h-4 w-4" />
          </button>
        </div>
      }
    >
      <div className="mb-2 flex gap-1 border-b border-line pb-2" role="tablist">
        {tabs.map(({ id, label, count }) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)} className={`tab ${tab === id ? "tab-active" : ""}`}>
            {label} {count ? <span className="badge ml-1">{count}</span> : null}
          </button>
        ))}
      </div>
      {tab === "important" ? (
        <ul className="divide-y divide-line/60 overflow-y-auto">
          {inbox.messages.map((m) => (
            <li key={m.subject} className="flex gap-3 py-2">
              <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${m.unread ? (m.from === inbox.messages[0].from ? "bg-warm" : "bg-glow") : "bg-transparent"}`} />
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline gap-2">
                  <span className="truncate text-[14px] font-semibold">{m.from}</span>
                  <span className="ml-auto shrink-0 text-[11.5px] text-text-dim">
                    {dayOffset(m.time, now, tz) === 0 ? formatTime(m.time, tz, lang) : relativeDay(m.time, now, tz, lang)}
                  </span>
                </div>
                <div className="truncate text-[13px]">{m.subject}</div>
                <div className="flex items-center gap-2">
                  <span className="truncate text-[12px] text-text-dim">{m.preview}</span>
                  {m.attachment && <Paperclip className="h-3.5 w-3.5 shrink-0 text-text-mute" />}
                </div>
              </div>
              <Star className="mt-1 h-4 w-4 shrink-0 text-warm/80" strokeWidth={1.7} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="py-4 text-center text-sm text-text-dim">{tab === "drafts" ? `${inbox.counts.drafts} ${t("inbox.drafts").toLowerCase()}` : `${inbox.counts.others}`}</p>
      )}
    </Card>
  );
}
