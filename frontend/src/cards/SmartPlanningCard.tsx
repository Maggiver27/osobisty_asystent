import { CircleCheck, Clock3, Sparkles } from "lucide-react";
import { useState } from "react";

import { Card } from "../components/Card";
import { durationLabel, formatTime } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import type { Dashboard } from "../lib/types";

export function SmartPlanningCard({ data, tz }: { data: Dashboard["smart_planning"]; tz: string }) {
  const t = useT();
  const lang = useLang();
  const [note, setNote] = useState(false);
  return (
    <Card title={t("planning.title")} icon={Sparkles} testId="card-planning">
      <div className="flex gap-4">
        <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full border-2 border-glow/70 text-[18px] font-semibold shadow-[0_0_18px_rgb(56_189_248/0.35)]">
          AI
        </div>
        <div className="min-w-0 flex-1">
          <p className="mb-1.5 text-[13.5px]">{t("planning.intro")}</p>
          <ul className="space-y-1">
            {data.suggestions.map((s) => (
              <li key={s} className="flex items-start gap-2 text-[12.5px] text-text-dim">
                <CircleCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ok" /> {s}
              </li>
            ))}
          </ul>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" className="btn-primary" onClick={() => setNote(true)}>
          {t("planning.apply", { count: data.suggestions.length })}
        </button>
        <button type="button" className="btn-ghost" onClick={() => setNote(true)}>
          {t("planning.details")}
        </button>
      </div>
      {note && <p className="mt-2 text-[12px] text-warm">{t("planning.soon")}</p>}
      {data.focus && (
        <div className="mt-3 flex gap-3 rounded-xl border border-line bg-ink-850/60 p-3">
          <Clock3 className="h-5 w-5 shrink-0 text-warm" />
          <div className="text-[12.5px]">
            <div className="font-semibold tracking-wide text-text uppercase">{t("planning.focus")}</div>
            <div className="text-text">
              {formatTime(data.focus.start, tz, lang)} – {formatTime(data.focus.end, tz, lang)} · {durationLabel(data.focus.start, data.focus.end, lang)}
            </div>
            <div className="text-text-dim">{data.focus.reason}</div>
          </div>
        </div>
      )}
    </Card>
  );
}
