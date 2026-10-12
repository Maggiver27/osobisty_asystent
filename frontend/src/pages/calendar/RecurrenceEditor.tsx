import { Choice, Field, Group } from "../../components/Form";
import type { ShiftRule } from "../../lib/calendar";
import { addDays, dayLabel, weekdayIndex, type Day } from "../../lib/days";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import { useCalendars as useShiftCalendars } from "../../lib/shifts";

const BYDAY = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"];
const MONDAY = "2026-10-12";

export type Repeat = {
  mode: "none" | "daily" | "weekly" | "monthly" | "yearly" | "shift" | "custom";
  interval: number;
  days: string[];
  monthly: "day" | "nth" | "last";
  end: "never" | "count" | "until";
  count: number;
  until: Day;
  raw: string;
  shift: ShiftRule | null;
};

export function parseRepeat(rrule: string | null, shift: ShiftRule | null, start: Day): Repeat {
  const base: Repeat = { mode: "none", interval: 1, days: [BYDAY[weekdayIndex(start)]], monthly: "day", end: "never", count: 10, until: addDays(start, 90), raw: rrule ?? "", shift: null };
  if (shift) return { ...base, mode: "shift", shift };
  if (!rrule) return base;
  const parts = Object.fromEntries(rrule.split(";").map((p) => p.split("=") as [string, string]));
  const known = new Set(["FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY", "COUNT", "UNTIL", "WKST"]);
  const freq = parts.FREQ?.toLowerCase();
  if (!["daily", "weekly", "monthly", "yearly"].includes(freq) || Object.keys(parts).some((k) => !known.has(k))) return { ...base, mode: "custom" };
  const repeat: Repeat = { ...base, mode: freq as Repeat["mode"], interval: Number(parts.INTERVAL ?? 1) };
  if (freq === "weekly" && parts.BYDAY) repeat.days = parts.BYDAY.split(",");
  if (freq === "monthly" && parts.BYDAY) repeat.monthly = parts.BYDAY.startsWith("-1") ? "last" : "nth";
  if (freq !== "weekly" && freq !== "monthly" && parts.BYDAY) return { ...base, mode: "custom" };
  if (parts.COUNT) Object.assign(repeat, { end: "count", count: Number(parts.COUNT) });
  if (parts.UNTIL) Object.assign(repeat, { end: "until", until: `${parts.UNTIL.slice(0, 4)}-${parts.UNTIL.slice(4, 6)}-${parts.UNTIL.slice(6, 8)}` });
  return repeat;
}

/** Stan edytora → RRULE (albo reguła wg grafiku). */
export function buildRepeat(r: Repeat, start: Day, allDay: boolean): { rrule: string | null; shift_rule: ShiftRule | null } {
  if (r.mode === "none") return { rrule: null, shift_rule: null };
  if (r.mode === "shift") return { rrule: null, shift_rule: r.shift };
  if (r.mode === "custom") return { rrule: r.raw.trim() || null, shift_rule: null };
  const parts = [`FREQ=${r.mode.toUpperCase()}`];
  if (r.interval > 1) parts.push(`INTERVAL=${r.interval}`);
  if (r.mode === "weekly" && r.days.length) parts.push(`BYDAY=${BYDAY.filter((d) => r.days.includes(d)).join(",")}`);
  if (r.mode === "monthly") {
    const weekday = BYDAY[weekdayIndex(start)];
    const nth = Math.ceil(Number(start.slice(8)) / 7);
    if (r.monthly === "nth") parts.push(`BYDAY=${nth}${weekday}`);
    else if (r.monthly === "last") parts.push(`BYDAY=-1${weekday}`);
  }
  if (r.end === "count") parts.push(`COUNT=${Math.max(1, r.count)}`);
  if (r.end === "until") parts.push(`UNTIL=${r.until.replaceAll("-", "")}${allDay ? "" : "T235959"}`);
  return { rrule: parts.join(";"), shift_rule: null };
}

type ShiftOn = ShiftRule["on"];

export function RecurrenceEditor({ value, onChange, start, shiftOptions = ["off", "codes", "after"] }: { value: Repeat; onChange: (r: Repeat) => void; start: Day; shiftOptions?: ShiftOn[] }) {
  const t = useT();
  const lang = useLang();
  const shiftCalendars = useShiftCalendars().data ?? [];
  const set = (patch: Partial<Repeat>) => onChange({ ...value, ...patch });
  const weekday = dayLabel(start, lang, { weekday: "long" });
  const nth = Math.ceil(Number(start.slice(8)) / 7);
  const modes: Repeat["mode"][] = ["none", "daily", "weekly", "monthly", "yearly", ...(shiftCalendars.length ? (["shift"] as const) : []), "custom"];

  return (
    <div className="space-y-3 rounded-xl border border-line p-3">
      <Group label={t("cal.repeat")}>
        <Choice value={value.mode} onChange={(mode) => set({ mode, shift: mode === "shift" ? (value.shift ?? { calendar_id: shiftCalendars[0]?.id, on: "off", codes: [], until: null }) : value.shift })} options={modes.map((id) => ({ id, label: t(`cal.repeat.${id}` as TranslationKey) }))} />
      </Group>
      {["daily", "weekly", "monthly", "yearly"].includes(value.mode) && (
        <>
          <Field label={t("cal.repeat.every")}>
            <input className="input max-w-[110px]" type="number" min={1} max={99} value={value.interval} onChange={(e) => set({ interval: Math.max(1, Number(e.target.value) || 1) })} />
          </Field>
          {value.mode === "weekly" && (
            <Group label={t("cal.repeat.days")}>
              <div className="flex flex-wrap gap-1.5">
                {BYDAY.map((code, i) => (
                  <button
                    key={code}
                    type="button"
                    aria-pressed={value.days.includes(code)}
                    onClick={() => set({ days: value.days.includes(code) ? value.days.filter((d) => d !== code) : [...value.days, code] })}
                    className={`tab border border-line ${value.days.includes(code) ? "tab-active" : ""}`}
                  >
                    {dayLabel(addDays(MONDAY, i), lang, { weekday: "short" })}
                  </button>
                ))}
              </div>
            </Group>
          )}
          {value.mode === "monthly" && (
            <Choice
              value={value.monthly}
              onChange={(monthly) => set({ monthly })}
              options={[
                { id: "day", label: t("cal.repeat.monthDay", { day: Number(start.slice(8)) }) },
                { id: "nth", label: t("cal.repeat.nth", { n: nth, weekday }) },
                { id: "last", label: t("cal.repeat.last", { weekday }) },
              ]}
            />
          )}
          <Group label={t("cal.repeat.end")}>
            <div className="flex flex-wrap items-center gap-2">
              <Choice
                value={value.end}
                onChange={(end) => set({ end })}
                options={[
                  { id: "never", label: t("cal.repeat.never") },
                  { id: "count", label: t("cal.repeat.count") },
                  { id: "until", label: t("cal.repeat.until") },
                ]}
              />
              {value.end === "count" && <input className="input w-24" type="number" min={1} max={999} aria-label={t("cal.repeat.count")} value={value.count} onChange={(e) => set({ count: Number(e.target.value) || 1 })} />}
              {value.end === "until" && <input className="input w-auto" type="date" aria-label={t("cal.repeat.until")} value={value.until} onChange={(e) => e.target.value && set({ until: e.target.value })} />}
            </div>
          </Group>
        </>
      )}
      {value.mode === "shift" && value.shift && (
        <div className="space-y-3">
          <p className="text-[12px] text-text-dim">{t("cal.repeat.shiftNote")}</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t("cal.repeat.shiftCalendar")}>
              <select className="input" value={value.shift.calendar_id} onChange={(e) => set({ shift: { ...value.shift!, calendar_id: Number(e.target.value), codes: [] } })}>
                {shiftCalendars.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field label={t("cal.repeat.shiftWhen")}>
              <select className="input" value={value.shift.on} onChange={(e) => set({ shift: { ...value.shift!, on: e.target.value as ShiftOn } })}>
                {shiftOptions.map((on) => (
                  <option key={on} value={on}>
                    {t(`cal.repeat.shift.${on}` as TranslationKey)}
                  </option>
                ))}
              </select>
            </Field>
          </div>
          {value.shift.on !== "off" && (
            <div className="flex flex-wrap gap-1.5" role="group" aria-label={t("cal.repeat.shift.codes")}>
              {(shiftCalendars.find((c) => c.id === value.shift!.calendar_id)?.types ?? []).map((type) => (
                <button
                  key={type.id}
                  type="button"
                  aria-pressed={value.shift!.codes.includes(type.code)}
                  onClick={() => set({ shift: { ...value.shift!, codes: value.shift!.codes.includes(type.code) ? value.shift!.codes.filter((c) => c !== type.code) : [...value.shift!.codes, type.code] } })}
                  className={`tab border border-line ${value.shift!.codes.includes(type.code) ? "tab-active" : ""}`}
                >
                  {type.code} · {type.name}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
      {value.mode === "custom" && (
        <Field label="RRULE" hint={t("cal.repeat.customHint")}>
          <input className="input font-mono" value={value.raw} onChange={(e) => set({ raw: e.target.value.toUpperCase() })} placeholder="FREQ=MONTHLY;BYDAY=-1FR" />
        </Field>
      )}
    </div>
  );
}
