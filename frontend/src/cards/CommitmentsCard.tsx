import { CircleUserRound, EllipsisVertical, Handshake, Plus, Send } from "lucide-react";
import { useState } from "react";

import { Card, LinkAction } from "../components/Card";
import { dayOffset, relativeDay } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import type { Commitment, Dashboard } from "../lib/types";

type Tab = "mine" | "waiting" | "follow_ups";

function dueColor(offset: number) {
  if (offset <= 0) return "bg-warm";
  if (offset <= 2) return "bg-glow";
  return "bg-[#facc15]";
}

export function CommitmentsCard({ data, now, tz }: { data: Dashboard["commitments"]; now: Date; tz: string }) {
  const t = useT();
  const lang = useLang();
  const [tab, setTab] = useState<Tab>("mine");
  const tabs: { id: Tab; label: string; items: Commitment[] }[] = [
    { id: "mine", label: t("commitments.mine"), items: data.mine },
    { id: "waiting", label: t("commitments.waiting"), items: data.waiting },
    { id: "follow_ups", label: t("commitments.followups"), items: data.follow_ups },
  ];
  const items = tabs.find((x) => x.id === tab)?.items ?? [];
  return (
    <Card
      title={t("commitments.title")}
      icon={Handshake}
      testId="card-commitments"
      actions={
        <div className="flex items-center gap-2">
          <LinkAction label={t("common.viewAll")} />
          <button type="button" className="icon-btn" aria-label={t("common.add")}>
            <Plus className="h-4 w-4" />
          </button>
        </div>
      }
    >
      <div className="mb-2 flex gap-1 border-b border-line pb-2" role="tablist">
        {tabs.map(({ id, label, items: list }) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)} className={`tab ${tab === id ? "tab-active" : ""}`}>
            {label} <span className="badge ml-1">{list.length}</span>
          </button>
        ))}
      </div>
      <ul className="divide-y divide-line/60 overflow-y-auto">
        {items.map((item) => {
          const offset = dayOffset(item.due, now, tz);
          const Icon = tab === "mine" ? Send : CircleUserRound;
          return (
            <li key={item.title} className="flex items-center gap-3 py-2">
              <Icon className={`h-5 w-5 shrink-0 ${tab === "mine" ? "text-warm" : "text-glow"}`} strokeWidth={1.7} />
              <div className="min-w-0 flex-1">
                <div className="truncate text-[14px] font-medium">{item.title}</div>
                <div className="truncate text-[12px] text-text-dim">{item.detail}</div>
              </div>
              <span className="flex shrink-0 items-center gap-1.5 text-[12.5px]">
                <span className={`h-2 w-2 rounded-full ${dueColor(offset)}`} />
                {offset > 1 ? (lang === "pl" ? `${offset} dni` : `${offset} days`) : relativeDay(item.due, now, tz, lang)}
              </span>
              <EllipsisVertical className="h-4 w-4 shrink-0 text-text-mute" />
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
