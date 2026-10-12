import { CalendarClock, EllipsisVertical, Plus, Video } from "lucide-react";
import { useNavigate } from "react-router";

import { Card, LinkAction } from "../components/Card";
import { formatTime } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import type { AgendaItem } from "../lib/types";

export const BAR: Record<string, string> = {
  blue: "bg-glow",
  orange: "bg-warm",
  purple: "bg-violet",
  green: "bg-ok",
  red: "bg-hot",
};

export function AgendaCard({ items, now, tz }: { items: AgendaItem[]; now: Date; tz: string }) {
  const t = useT();
  const lang = useLang();
  const navigate = useNavigate();
  return (
    <Card
      title={t("agenda.title")}
      icon={CalendarClock}
      testId="card-agenda"
      actions={
        <div className="flex items-center gap-2">
          <LinkAction label={t("agenda.calendar")} onClick={() => navigate("/kalendarz")} />
          <button type="button" className="icon-btn" aria-label={t("common.add")} onClick={() => navigate("/kalendarz")}>
            <Plus className="h-4 w-4" />
          </button>
        </div>
      }
    >
      {items.length === 0 && <p className="text-sm text-text-dim">{t("agenda.empty")}</p>}
      <ul className="-mx-1 space-y-1 overflow-y-auto">
        {items.map((item) => {
          const live = new Date(item.start) <= now && now < new Date(item.end);
          return (
            <li key={item.start + item.title} className={`flex items-center gap-3 rounded-lg px-1.5 py-1.5 ${live ? "bg-accent/12 ring-1 ring-accent/30" : ""}`}>
              <div className="w-11 shrink-0 text-[12.5px] leading-tight text-text-dim tabular-nums">
                <div className="text-text">{formatTime(item.start, tz, lang)}</div>
                <div>{formatTime(item.end, tz, lang)}</div>
              </div>
              <span
                className={`h-9 w-[3px] shrink-0 rounded-full ${item.color.startsWith("#") ? "" : (BAR[item.color] ?? "bg-glow")}`}
                style={item.color.startsWith("#") ? { background: item.color } : undefined}
              />
              <div className="min-w-0 flex-1">
                <div className="truncate text-[14px] font-medium">{item.title}</div>
                <div className="truncate text-[12px] text-text-dim">{item.subtitle}</div>
              </div>
              {live && <span className="chip border-accent/60 bg-accent/30 text-text normal-case">{t("agenda.now")}</span>}
              {item.video && <Video className="h-4 w-4 text-text-dim" strokeWidth={1.7} />}
              <EllipsisVertical className="h-4 w-4 text-text-mute" />
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
