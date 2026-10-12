import { useState } from "react";

import { ErrorText, Field } from "../../components/Form";
import { dayKey } from "../../lib/format";
import { useT } from "../../lib/i18n";
import { shiftApi, typeInput, useShiftActions, type ShiftCalendar } from "../../lib/shifts";
import { PatternPicker } from "./PatternPicker";

/** Wersje wzorca: nowy wzorzec obowiązuje od wybranego dnia, a wcześniejsze dni zostają po staremu. */
export function PatternPanel({ calendar }: { calendar: ShiftCalendar }) {
  const t = useT();
  const actions = useShiftActions();
  const today = dayKey(new Date(), calendar.timezone);
  const current = calendar.rosters.at(-1);
  const [pattern, setPattern] = useState(current?.pattern ?? "4D 4O");
  const [anchor, setAnchor] = useState(today);
  const [validFrom, setValidFrom] = useState(today);
  const [note, setNote] = useState("");
  const [endDay, setEndDay] = useState(today);

  return (
    <div className="space-y-5">
      <ul className="space-y-1.5" aria-label={t("sh.pattern.versions")}>
        {calendar.rosters.length === 0 && <li className="text-[13px] text-text-dim">{t("sh.pattern.none")}</li>}
        {calendar.rosters.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-line px-3 py-2 text-[13px]">
            <span className="font-mono font-semibold">{r.pattern}</span>
            <span className="text-text-dim">{t("sh.pattern.range", { from: r.valid_from, to: r.valid_to ?? "…" })}</span>
            <span className="text-text-mute">{t("sh.pattern.anchorShort", { day: r.anchor })}</span>
            {r.note && <span className="text-text-dim">· {r.note}</span>}
          </li>
        ))}
      </ul>

      <div className="space-y-3 border-t border-line pt-4">
        <h3 className="card-title">{t("sh.pattern.change")}</h3>
        <PatternPicker
          pattern={pattern}
          anchor={anchor}
          types={calendar.types.map(typeInput)}
          timezone={calendar.timezone}
          onPattern={setPattern}
          onAnchor={setAnchor}
          previewFrom={validFrom}
        />
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("sh.pattern.validFrom")} hint={t("sh.pattern.validFromHint")}>
            <input className="input" type="date" value={validFrom} onChange={(e) => e.target.value && setValidFrom(e.target.value)} />
          </Field>
          <Field label={t("sh.pattern.note")}>
            <input className="input" value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} />
          </Field>
        </div>
        <button
          type="button"
          className="btn-primary"
          disabled={actions.pending || !pattern.trim()}
          onClick={() => actions.run(() => shiftApi.setPattern(calendar.id, { pattern: pattern.trim(), anchor, valid_from: validFrom, note }))}
        >
          {t("sh.pattern.save")}
        </button>
      </div>

      {current && !current.valid_to && (
        <div className="space-y-3 border-t border-line pt-4">
          <h3 className="card-title">{t("sh.pattern.end")}</h3>
          <div className="flex flex-wrap items-end gap-3">
            <Field label={t("sh.pattern.lastDay")}>
              <input className="input" type="date" value={endDay} onChange={(e) => e.target.value && setEndDay(e.target.value)} />
            </Field>
            <button type="button" className="btn-ghost" disabled={actions.pending} onClick={() => actions.run(() => shiftApi.endPattern(calendar.id, endDay))}>
              {t("sh.pattern.endButton")}
            </button>
          </div>
        </div>
      )}
      <ErrorText>{actions.error}</ErrorText>
    </div>
  );
}
