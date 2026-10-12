import { Bell, CalendarDays, Mail, Sparkles, Target } from "lucide-react";
import type { ReactNode } from "react";

import { Card } from "../components/Card";
import { formatLongDate } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import { plural } from "../lib/plural";
import type { Dashboard } from "../lib/types";

function greetingKey(now: Date, tz: string) {
  const hour = Number(new Intl.DateTimeFormat("en-GB", { hour: "numeric", hour12: false, timeZone: tz }).format(now));
  if (hour < 5) return "briefing.night" as const;
  if (hour < 12) return "briefing.morning" as const;
  if (hour < 18) return "briefing.afternoon" as const;
  return "briefing.evening" as const;
}

function ProgressRing({ value }: { value: number }) {
  const r = 46;
  const c = 2 * Math.PI * r;
  return (
    <svg viewBox="0 0 110 110" className="h-[104px] w-[104px] shrink-0" aria-hidden>
      <defs>
        <linearGradient id="ring" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#38bdf8" />
          <stop offset="1" stopColor="#2563eb" />
        </linearGradient>
        <radialGradient id="ring-sun" cx="0.5" cy="0.62" r="0.6">
          <stop offset="0" stopColor="#ffb347" />
          <stop offset="0.35" stopColor="#c2410c" stopOpacity="0.8" />
          <stop offset="1" stopColor="#0b1d3d" stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle cx="55" cy="55" r="40" fill="#0b1d3d" />
      <circle cx="55" cy="55" r="40" fill="url(#ring-sun)" />
      <path d="M17 70 L35 52 L46 61 L60 45 L77 60 L93 50 L93 75 Q55 100 17 75 Z" fill="#081429" opacity="0.9" />
      <circle cx="55" cy="55" r={r} fill="none" stroke="rgb(80 160 255 / 0.15)" strokeWidth="5" />
      <circle
        cx="55"
        cy="55"
        r={r}
        fill="none"
        stroke="url(#ring)"
        strokeWidth="5"
        strokeLinecap="round"
        strokeDasharray={`${c * value} ${c}`}
        transform="rotate(-90 55 55)"
      />
    </svg>
  );
}

type Props = { data: Dashboard["briefing"]; name: string; now: Date; tz: string; shift?: ReactNode };

export function BriefingCard({ data, name, now, tz, shift }: Props) {
  const t = useT();
  const lang = useLang();
  const summary =
    lang === "pl"
      ? `Masz dziś ${data.priorities} ${plural(lang, data.priorities, ["priorytet", "priorytety", "priorytetów"])}, ${data.meetings} ${plural(lang, data.meetings, ["spotkanie", "spotkania", "spotkań"])} i ${data.follow_ups} ${plural(lang, data.follow_ups, ["follow-up", "follow-upy", "follow-upów"])}.`
      : t("briefing.summary", data);
  const tiles = [
    { icon: Target, value: data.priorities, label: t("briefing.priorities") },
    { icon: CalendarDays, value: data.meetings, label: t("briefing.meetings") },
    { icon: Bell, value: data.follow_ups, label: t("briefing.followups"), warm: true },
    { icon: Mail, value: data.new_messages, label: t("briefing.messages") },
  ];
  return (
    <Card
      title={t("briefing.title")}
      icon={Sparkles}
      testId="card-briefing"
      actions={<span className="hidden text-[11.5px] tracking-wide text-text-dim uppercase sm:inline">{formatLongDate(now, tz, lang)}</span>}
    >
      <div className="flex items-center gap-4">
        <ProgressRing value={data.progress} />
        <div className="min-w-0">
          <p className="mb-1.5 text-[19px] font-medium">
            {t(greetingKey(now, tz))}
            {name ? `, ${name}` : ""}.
          </p>
          <p className="text-[14px] leading-snug text-text-dim">{summary}</p>
          <p className="text-[14px] text-text-dim">{t("briefing.ontrack")}</p>
          {shift}
        </div>
      </div>
      <div className="mt-4 grid grid-cols-4 gap-2">
        {tiles.map(({ icon: Icon, value, label, warm }) => (
          <div key={label} className="rounded-xl border border-line bg-ink-850/60 px-2.5 py-2">
            <div className="flex items-center gap-2">
              <Icon className={`h-5 w-5 ${warm ? "text-warm" : "text-glow"}`} strokeWidth={1.7} />
              <span className="text-[20px] font-semibold tabular-nums">{value}</span>
            </div>
            <div className="mt-0.5 truncate text-[11px] text-text-dim">{label}</div>
          </div>
        ))}
      </div>
    </Card>
  );
}
