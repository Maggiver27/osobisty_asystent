import { ChevronDown, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { ErrorText, Field, Toggle } from "../../components/Form";
import { useLang, useT } from "../../lib/i18n";
import { addDays, dayLabel } from "../../lib/days";
import { KINDS, shiftApi, TIMED_KINDS, typeInput, useShiftActions, type ShiftCalendar, type ShiftTypeInput } from "../../lib/shifts";
import { CodeBadge, kindLabel } from "./common";

const MONDAY = "2026-10-12";

/** Pola jednego rodzaju zmiany. Godziny tylko dla pracy, dyżuru i szkolenia. */
export function TypeForm({ value, onChange, onRemove }: { value: ShiftTypeInput; onChange: (v: ShiftTypeInput) => void; onRemove?: () => void }) {
  const t = useT();
  const lang = useLang();
  const [more, setMore] = useState(value.weekday_times.length > 0 || value.rate !== null || value.break_paid);
  const set = <K extends keyof ShiftTypeInput>(key: K, v: ShiftTypeInput[K]) => onChange({ ...value, [key]: v });
  const timed = TIMED_KINDS.includes(value.kind);
  const weekdays = Array.from({ length: 7 }, (_, i) => dayLabel(addDays(MONDAY, i), lang, { weekday: "short" }));

  return (
    <div className="space-y-3 rounded-xl border border-line p-3" data-testid={`type-${value.code || "new"}`}>
      <div className="flex items-center gap-2">
        <CodeBadge code={value.code || "?"} color={value.color} />
        <span className="flex-1 truncate text-[14px] font-medium">
          {value.icon && <span aria-hidden>{value.icon} </span>}
          {value.name || t("sh.type.new")}
        </span>
        {onRemove && (
          <button type="button" className="icon-btn" onClick={onRemove} aria-label={t("sh.type.remove")} title={t("sh.type.remove")}>
            <Trash2 className="h-4 w-4" />
          </button>
        )}
      </div>
      <div className="grid grid-cols-[72px_1fr] gap-3 sm:grid-cols-[72px_1fr_1fr]">
        <Field label={t("sh.type.code")}>
          <input
            className="input text-center font-bold uppercase"
            value={value.code}
            maxLength={1}
            pattern="[A-Z]"
            onChange={(e) => set("code", e.target.value.toUpperCase().replace(/[^A-Z]/g, ""))}
          />
        </Field>
        <Field label={t("sh.type.name")}>
          <input className="input" value={value.name} maxLength={60} onChange={(e) => set("name", e.target.value)} />
        </Field>
        <Field label={t("sh.type.kind")}>
          <select
            className="input"
            value={value.kind}
            onChange={(e) => {
              const kind = e.target.value as ShiftTypeInput["kind"];
              const keepTimes = TIMED_KINDS.includes(kind);
              onChange({ ...value, kind, start: keepTimes ? (value.start ?? "08:00") : null, end: keepTimes ? (value.end ?? "16:00") : null });
            }}
          >
            {KINDS.map((k) => (
              <option key={k} value={k}>
                {kindLabel(k, t)}
              </option>
            ))}
          </select>
        </Field>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {timed && (
          <>
            <Field label={t("sh.type.start")}>
              <input className="input" type="time" required value={value.start ?? ""} onChange={(e) => set("start", e.target.value || null)} />
            </Field>
            <Field label={t("sh.type.end")}>
              <input className="input" type="time" required value={value.end ?? ""} onChange={(e) => set("end", e.target.value || null)} />
            </Field>
            <Field label={t("sh.type.break")}>
              <input className="input" type="number" min={0} max={600} value={value.break_minutes} onChange={(e) => set("break_minutes", Math.max(0, Number(e.target.value) || 0))} />
            </Field>
          </>
        )}
        <Field label={t("sh.type.alarm")} hint={t("sh.type.alarmHint")}>
          <input
            className="input"
            type="number"
            min={0}
            max={1440}
            value={value.alarm_minutes ?? ""}
            onChange={(e) => set("alarm_minutes", e.target.value === "" ? null : Math.max(0, Number(e.target.value)))}
          />
        </Field>
        <Field label={t("sh.type.color")}>
          <input className="input h-[38px] p-1" type="color" value={value.color} onChange={(e) => set("color", e.target.value)} />
        </Field>
        <Field label={t("sh.type.icon")} hint={t("sh.type.iconHint")}>
          <input className="input text-center" value={value.icon} maxLength={4} placeholder="☀️" onChange={(e) => set("icon", e.target.value.trim())} />
        </Field>
      </div>
      <button type="button" className="flex items-center gap-1 text-[12.5px] text-text-dim hover:text-text" aria-expanded={more} onClick={() => setMore(!more)}>
        <ChevronDown className={`h-4 w-4 transition ${more ? "rotate-180" : ""}`} /> {t("sh.type.more")}
      </button>
      {more && (
        <div className="space-y-3">
          {timed && <Toggle label={t("sh.type.breakPaid")} checked={value.break_paid} onChange={(v) => set("break_paid", v)} />}
          <Field label={t("sh.type.rate")} hint={t("sh.type.rateHint")}>
            <input
              className="input max-w-[160px]"
              type="number"
              min={0}
              step="0.01"
              value={value.rate ?? ""}
              onChange={(e) => set("rate", e.target.value === "" ? null : Math.max(0, Number(e.target.value)))}
            />
          </Field>
          {timed && (
            <div className="space-y-2">
              <span className="block text-[12.5px] text-text-dim">{t("sh.type.weekdayTimes")}</span>
              {value.weekday_times.map((w, i) => (
                <div key={i} className="flex flex-wrap items-center gap-2">
                  <select
                    className="input w-auto"
                    aria-label={t("sh.type.weekday")}
                    value={w.weekday}
                    onChange={(e) => set("weekday_times", value.weekday_times.map((x, j) => (j === i ? { ...x, weekday: Number(e.target.value) } : x)))}
                  >
                    {weekdays.map((name, d) => (
                      <option key={d} value={d + 1}>
                        {name}
                      </option>
                    ))}
                  </select>
                  <input className="input w-auto" type="time" aria-label={t("sh.type.start")} value={w.start} onChange={(e) => set("weekday_times", value.weekday_times.map((x, j) => (j === i ? { ...x, start: e.target.value } : x)))} />
                  <input className="input w-auto" type="time" aria-label={t("sh.type.end")} value={w.end} onChange={(e) => set("weekday_times", value.weekday_times.map((x, j) => (j === i ? { ...x, end: e.target.value } : x)))} />
                  <button type="button" className="icon-btn" aria-label={t("sh.type.remove")} onClick={() => set("weekday_times", value.weekday_times.filter((_, j) => j !== i))}>
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
              <button
                type="button"
                className="btn-ghost px-3 py-1.5 text-[12.5px]"
                onClick={() => set("weekday_times", [...value.weekday_times, { weekday: 6, start: value.start ?? "08:00", end: value.end ?? "16:00" }])}
              >
                <Plus className="h-4 w-4" /> {t("sh.type.addWeekday")}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export const blankType = (code = ""): ShiftTypeInput => ({
  code,
  name: "",
  kind: "work",
  start: "08:00",
  end: "16:00",
  break_minutes: 0,
  break_paid: false,
  color: "#f59e0b",
  icon: "",
  alarm_minutes: null,
  weekday_times: [],
  rate: null,
});

/** Edycja rodzajów zmian istniejącego grafiku: każdy zapisuje się osobno (i da się go cofnąć w historii). */
export function TypesEditor({ calendar }: { calendar: ShiftCalendar }) {
  const t = useT();
  const actions = useShiftActions();
  const [drafts, setDrafts] = useState<Record<number, ShiftTypeInput>>({});
  const [fresh, setFresh] = useState<ShiftTypeInput | null>(null);

  return (
    <div className="space-y-3">
      {calendar.types.map((type) => {
        const draft = drafts[type.id] ?? typeInput(type);
        const dirty = JSON.stringify(draft) !== JSON.stringify(typeInput(type));
        return (
          <div key={type.id} className="space-y-2">
            <TypeForm
              value={draft}
              onChange={(v) => setDrafts({ ...drafts, [type.id]: v })}
              onRemove={() => {
                if (window.confirm(t("sh.type.confirmRemove", { name: type.name }))) void actions.run(() => shiftApi.deleteType(type.id));
              }}
            />
            {dirty && (
              <div className="flex gap-2">
                <button
                  type="button"
                  className="btn-primary px-3 py-1.5 text-[12.5px]"
                  disabled={actions.pending}
                  onClick={async () => {
                    if (await actions.run(() => shiftApi.patchType(calendar.id, type.id, draft))) {
                      const { [type.id]: _, ...rest } = drafts;
                      setDrafts(rest);
                    }
                  }}
                >
                  {t("common.save")}
                </button>
                <button
                  type="button"
                  className="btn-ghost px-3 py-1.5 text-[12.5px]"
                  onClick={() => {
                    const { [type.id]: _, ...rest } = drafts;
                    setDrafts(rest);
                  }}
                >
                  {t("common.cancel")}
                </button>
              </div>
            )}
          </div>
        );
      })}
      {fresh ? (
        <div className="space-y-2">
          <TypeForm value={fresh} onChange={setFresh} onRemove={() => setFresh(null)} />
          <button
            type="button"
            className="btn-primary px-3 py-1.5 text-[12.5px]"
            disabled={actions.pending || !fresh.code || !fresh.name}
            onClick={async () => {
              if (await actions.run(() => shiftApi.addType(calendar.id, fresh))) setFresh(null);
            }}
          >
            {t("common.add")}
          </button>
        </div>
      ) : (
        <button type="button" className="btn-ghost" onClick={() => setFresh(blankType(nextFreeCode(calendar.types.map((x) => x.code))))}>
          <Plus className="h-4 w-4" /> {t("sh.type.add")}
        </button>
      )}
      <ErrorText>{actions.error}</ErrorText>
    </div>
  );
}

export function nextFreeCode(used: string[]): string {
  return [..."SPTRZWEABFGHIJKLMQVXY"].find((c) => !used.includes(c) && c !== "O") ?? "";
}
