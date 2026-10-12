import { CalendarCheck2, FileEdit, FolderCheck, Sparkles, Activity } from "lucide-react";

import { Card, LinkAction } from "../components/Card";
import { dayOffset, formatTime, relativeDay } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import type { Dashboard } from "../lib/types";

const ICON = { briefing: Sparkles, draft: FileEdit, meeting: CalendarCheck2, files: FolderCheck } as const;

export function ActivityCard({ items, now, tz }: { items: Dashboard["activity"]; now: Date; tz: string }) {
  const t = useT();
  const lang = useLang();
  return (
    <Card title={t("activity.title")} icon={Activity} testId="card-activity" actions={<LinkAction label={t("common.viewAll")} />}>
      <ol className="relative space-y-2.5 overflow-y-auto pl-1">
        {items.map((item) => {
          const Icon = ICON[item.kind as keyof typeof ICON] ?? Sparkles;
          return (
            <li key={item.time + item.title} className="flex items-start gap-3">
              <span className="w-16 shrink-0 pt-0.5 text-[11.5px] text-text-dim">
                {dayOffset(item.time, now, tz) === 0 ? formatTime(item.time, tz, lang) : relativeDay(item.time, now, tz, lang)}
              </span>
              <Icon className="mt-0.5 h-[18px] w-[18px] shrink-0 text-glow" strokeWidth={1.7} />
              <div className="min-w-0 flex-1">
                <div className="truncate text-[13px] font-medium">{item.title}</div>
                <div className="truncate text-[11.5px] text-text-dim">{item.detail}</div>
              </div>
              {item.needs_review && (
                <button type="button" className="btn-ghost shrink-0 px-3 py-1 text-[12px]">
                  {t("activity.review")}
                </button>
              )}
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
