import { useEffect, useState } from "react";

import { ErrorText, Field } from "../../components/Form";
import { addDays, dayLabel, weekdayIndex, type Day } from "../../lib/days";
import { useLang, useT } from "../../lib/i18n";
import { previewPattern, useTemplates, type PreviewDay, type ShiftTypeInput } from "../../lib/shifts";
import { readableOn } from "./common";

type Props = {
  pattern: string;
  anchor: Day;
  types: ShiftTypeInput[];
  timezone: string;
  onPattern: (p: string) => void;
  onAnchor: (d: Day) => void;
  previewFrom?: Day;
};

/** Wybór wzorca (gotowy albo własny zapis) i podgląd 6 tygodni liczony przez serwer, czyli dokładnie tak jak potem w grafiku. */
export function PatternPicker({ pattern, anchor, types, timezone, onPattern, onAnchor, previewFrom }: Props) {
  const t = useT();
  const templates = useTemplates();
  const [preview, setPreview] = useState<PreviewDay[]>([]);
  const [error, setError] = useState<string | null>(null);
  const from = previewFrom ?? anchor;
  const start = addDays(from, -weekdayIndex(from));
  const typesKey = JSON.stringify(types);

  useEffect(() => {
    if (!pattern.trim() || !anchor) {
      setPreview([]);
      setError(null);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      previewPattern({ pattern, types, anchor, start, days: 42, timezone })
        .then((days) => !cancelled && (setPreview(days), setError(null)))
        .catch((e: Error) => !cancelled && (setPreview([]), setError(e.message)));
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
    // typesKey zamiast types: nowa tablica przy każdym renderze nie powinna wysyłać zapytania.
  }, [pattern, anchor, start, typesKey, timezone]);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-1.5" role="group" aria-label={t("sh.pattern.templates")}>
        {templates.data?.map((tpl) => (
          <button
            key={tpl.key}
            type="button"
            aria-pressed={pattern === tpl.pattern}
            onClick={() => onPattern(tpl.pattern)}
            className={`tab border border-line text-left ${pattern === tpl.pattern ? "tab-active" : ""}`}
            title={tpl.pattern}
          >
            {tpl.name}
          </button>
        ))}
      </div>
      <div className="grid gap-3 sm:grid-cols-[1fr_180px]">
        <Field label={t("sh.pattern.own")} hint={t("sh.pattern.ownHint")}>
          <input className="input font-mono" value={pattern} maxLength={200} placeholder="2D 2N 4O" onChange={(e) => onPattern(e.target.value.toUpperCase())} />
        </Field>
        <Field label={t("sh.pattern.anchor")} hint={t("sh.pattern.anchorHint")}>
          <input className="input" type="date" value={anchor} required onChange={(e) => e.target.value && onAnchor(e.target.value)} />
        </Field>
      </div>
      <ErrorText>{error}</ErrorText>
      {preview.length > 0 && <PreviewGrid days={preview} start={start} anchor={anchor} />}
    </div>
  );
}

function PreviewGrid({ days, start, anchor }: { days: PreviewDay[]; start: Day; anchor: Day }) {
  const lang = useLang();
  const t = useT();
  const byDay = new Map(days.map((d) => [d.day, d]));
  const cells = Array.from({ length: 42 }, (_, i) => addDays(start, i));
  return (
    <div aria-label={t("sh.pattern.preview")} data-testid="pattern-preview">
      <div className="grid grid-cols-7 gap-1 pb-1 text-center text-[10.5px] text-text-mute uppercase">
        {cells.slice(0, 7).map((d) => (
          <span key={d}>{dayLabel(d, lang, { weekday: "short" })}</span>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-1">
        {cells.map((d) => {
          const item = byDay.get(d);
          const off = !item || item.kind === "off";
          return (
            <div
              key={d}
              title={item ? `${d} ${item.name}` : d}
              className={`flex h-9 flex-col items-center justify-center rounded-md text-[10px] leading-none ${d === anchor ? "ring-2 ring-glow" : ""} ${off ? "border border-line/60 text-text-mute" : ""}`}
              style={!off && item ? { background: item.color, color: readableOn(item.color) } : undefined}
            >
              <span className="opacity-80">{Number(d.slice(8))}</span>
              <span className="text-[12px] font-bold">{item && !off ? item.code : ""}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
