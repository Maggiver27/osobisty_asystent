import { Check, ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { useState } from "react";

import { Choice, ErrorText, Field, Group } from "../../components/Form";
import { dayKey } from "../../lib/format";
import { useT } from "../../lib/i18n";
import { DEFAULT_TYPES, shiftApi, TIMED_KINDS, useShiftActions, type CalendarInput, type ShiftCalendar, type ShiftTypeInput } from "../../lib/shifts";
import { PatternPicker } from "./PatternPicker";
import { blankType, nextFreeCode, TypeForm } from "./TypeForm";

const STEPS = ["sh.wizard.calendar", "sh.wizard.types", "sh.wizard.pattern"] as const;

/** Kreator: grafik, rodzaje zmian i wzorzec. Zapis jedną operacją (jedno „Cofnij” w historii). */
export function Wizard({ tz, onDone, onCancel, first }: { tz: string; onDone: (c: ShiftCalendar) => void; onCancel?: () => void; first: boolean }) {
  const t = useT();
  const actions = useShiftActions();
  const [step, setStep] = useState(0);
  const [calendar, setCalendar] = useState<CalendarInput>({
    name: first ? t("sh.wizard.myName") : "",
    owner: first ? "me" : "other",
    color: first ? "#38bdf8" : "#f472b6",
    timezone: tz,
    holiday_region: "england-and-wales",
  });
  const [types, setTypes] = useState<ShiftTypeInput[]>(DEFAULT_TYPES.map((x) => ({ ...x })));
  const [pattern, setPattern] = useState("2D 2N 4O");
  const [anchor, setAnchor] = useState(dayKey(new Date(), tz));
  const [noPattern, setNoPattern] = useState(false);

  const typesValid = types.length > 0 && types.every((x) => /^[A-Z]$/.test(x.code) && x.name.trim() && (!TIMED_KINDS.includes(x.kind) || (x.start && x.end)));
  const codes = types.map((x) => x.code);
  const duplicate = codes.find((c, i) => codes.indexOf(c) !== i);
  const canNext = step === 0 ? calendar.name.trim().length > 0 : step === 1 ? typesValid && !duplicate : true;

  async function create() {
    const created = await actions.run(() =>
      shiftApi.setup({ calendar, types, pattern: noPattern || !pattern.trim() ? null : pattern.trim(), anchor: noPattern ? null : anchor }),
    );
    if (created) onDone(created);
  }

  return (
    <div className="glass mx-auto max-w-3xl space-y-5 p-5" data-testid="wizard">
      <ol className="flex flex-wrap gap-2 text-[12.5px]">
        {STEPS.map((key, i) => (
          <li key={key} className={`flex items-center gap-2 rounded-full border px-3 py-1 ${i === step ? "border-glow text-text" : i < step ? "border-ok/60 text-ok" : "border-line text-text-mute"}`}>
            {i < step ? <Check className="h-3.5 w-3.5" /> : <span>{i + 1}.</span>} {t(key)}
          </li>
        ))}
      </ol>

      {step === 0 && (
        <div className="space-y-4">
          <p className="text-[13.5px] text-text-dim">{t("sh.wizard.intro")}</p>
          <Field label={t("sh.cal.name")}>
            <input className="input" value={calendar.name} maxLength={80} autoFocus onChange={(e) => setCalendar({ ...calendar, name: e.target.value })} />
          </Field>
          <Group label={t("sh.cal.owner")}>
            <Choice
              value={calendar.owner}
              onChange={(owner) => setCalendar({ ...calendar, owner })}
              options={[
                { id: "me", label: t("sh.cal.owner.me") },
                { id: "other", label: t("sh.cal.owner.other") },
              ]}
            />
          </Group>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label={t("sh.cal.color")}>
              <input className="input h-[38px] p-1" type="color" value={calendar.color} onChange={(e) => setCalendar({ ...calendar, color: e.target.value })} />
            </Field>
            <Field label={t("settings.timezone")}>
              <input className="input" value={calendar.timezone} onChange={(e) => setCalendar({ ...calendar, timezone: e.target.value })} />
            </Field>
            <Field label={t("sh.cal.holidays")}>
              <select className="input" value={calendar.holiday_region} onChange={(e) => setCalendar({ ...calendar, holiday_region: e.target.value as CalendarInput["holiday_region"] })}>
                <option value="england-and-wales">{t("sh.cal.holidays.uk")}</option>
                <option value="poland">{t("sh.cal.holidays.pl")}</option>
                <option value="none">{t("sh.cal.holidays.none")}</option>
              </select>
            </Field>
          </div>
        </div>
      )}

      {step === 1 && (
        <div className="space-y-3">
          <p className="text-[13.5px] text-text-dim">{t("sh.wizard.typesIntro")}</p>
          {types.map((type, i) => (
            <TypeForm key={i} value={type} onChange={(v) => setTypes(types.map((x, j) => (j === i ? v : x)))} onRemove={types.length > 1 ? () => setTypes(types.filter((_, j) => j !== i)) : undefined} />
          ))}
          <button type="button" className="btn-ghost" onClick={() => setTypes([...types, blankType(nextFreeCode(codes))])}>
            <Plus className="h-4 w-4" /> {t("sh.type.add")}
          </button>
          {duplicate && <ErrorText>{t("sh.type.duplicate", { code: duplicate })}</ErrorText>}
        </div>
      )}

      {step === 2 && (
        <div className="space-y-4">
          <p className="text-[13.5px] text-text-dim">{t("sh.wizard.patternIntro")}</p>
          <Choice
            value={noPattern ? "manual" : "pattern"}
            onChange={(v) => setNoPattern(v === "manual")}
            options={[
              { id: "pattern", label: t("sh.wizard.withPattern") },
              { id: "manual", label: t("sh.wizard.manual") },
            ]}
          />
          {!noPattern && <PatternPicker pattern={pattern} anchor={anchor} types={types} timezone={calendar.timezone} onPattern={setPattern} onAnchor={setAnchor} />}
        </div>
      )}

      <ErrorText>{actions.error}</ErrorText>
      <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
        {step > 0 ? (
          <button type="button" className="btn-ghost" onClick={() => setStep(step - 1)}>
            <ChevronLeft className="h-4 w-4" /> {t("sh.wizard.back")}
          </button>
        ) : (
          onCancel && (
            <button type="button" className="btn-ghost" onClick={onCancel}>
              {t("common.cancel")}
            </button>
          )
        )}
        <div className="flex-1" />
        {step < STEPS.length - 1 ? (
          <button type="button" className="btn-primary" disabled={!canNext} onClick={() => setStep(step + 1)}>
            {t("sh.wizard.next")} <ChevronRight className="h-4 w-4" />
          </button>
        ) : (
          <button type="button" className="btn-primary" disabled={actions.pending || (!noPattern && !pattern.trim())} onClick={create}>
            <Check className="h-4 w-4" /> {t("sh.wizard.create")}
          </button>
        )}
      </div>
    </div>
  );
}
