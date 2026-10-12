import { BriefcaseBusiness, Palmtree } from "lucide-react";
import { Link } from "react-router";

import { formatTime, relativeDay } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import { useShiftNow } from "../lib/shifts";

/** „Na zmianie: Dzień do 18:00” / „Następna: Noc jutro 18:00” / „Wolne: dzień 2 z 4”. */
export function useShiftText(now: Date, tz: string): { text: string; working: boolean } | null {
  const t = useT();
  const lang = useLang();
  const data = useShiftNow().data;
  if (!data) return null;
  if (data.current?.end) return { text: t("shifts.now", { name: data.current.name, end: formatTime(data.current.end, tz, lang) }), working: true };
  const parts: string[] = [];
  if (data.off_block) parts.push(t("shifts.off", { day: data.off_block.day, of: data.off_block.of }));
  if (data.next?.start) parts.push(t("shifts.next", { name: data.next.name, when: relativeDay(data.next.start, now, tz, lang, true).toLowerCase() }));
  return parts.length ? { text: parts.join(" · "), working: false } : null;
}

export function ShiftStatus({ tz, now, className = "" }: { tz: string; now: Date; className?: string }) {
  const info = useShiftText(now, tz);
  if (!info) return null;
  const Icon = info.working ? BriefcaseBusiness : Palmtree;
  return (
    <p className={`flex items-center gap-2 ${className}`} data-testid="shift-status">
      <Icon className={`h-4 w-4 shrink-0 ${info.working ? "text-glow" : "text-ok"}`} /> {info.text}
    </p>
  );
}

/** Chip w górnym pasku; prowadzi do grafiku. */
export function ShiftChip({ tz, now }: { tz: string; now: Date }) {
  const info = useShiftText(now, tz);
  if (!info) return null;
  const Icon = info.working ? BriefcaseBusiness : Palmtree;
  return (
    <Link
      to="/grafik"
      className="hidden items-center gap-2 rounded-full border border-line px-3 py-1 text-[12.5px] text-text-dim transition hover:border-line-strong hover:text-text lg:flex"
      data-testid="shift-chip"
    >
      <Icon className={`h-4 w-4 ${info.working ? "text-glow" : "text-ok"}`} /> <span className="max-w-[280px] truncate">{info.text}</span>
    </Link>
  );
}
