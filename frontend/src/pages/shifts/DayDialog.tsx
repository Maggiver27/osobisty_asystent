import { ArrowLeftRight, RotateCcw, Trash2 } from "lucide-react";
import { useState } from "react";

import { Choice, ErrorText, Field, Group } from "../../components/Form";
import { Modal } from "../../components/Modal";
import { capitalize } from "../../lib/format";
import { dayLabel, type Day } from "../../lib/days";
import { useLang, useT } from "../../lib/i18n";
import { shiftApi, TIMED_KINDS, useShiftActions, type ScheduleDay, type ShiftCalendar } from "../../lib/shifts";
import { CodeBadge, hours, kindLabel, minutesLabel } from "./common";

type Props = { day: Day; data?: ScheduleDay; calendars: ShiftCalendar[]; active: ShiftCalendar; tz: string; onClose: () => void };

export function DayDialog({ day, data, calendars, active, tz, onClose }: Props) {
  const t = useT();
  const lang = useLang();
  const actions = useShiftActions();
  const names = new Map(calendars.map((c) => [c.id, c.name]));

  const [code, setCode] = useState(active.types.find((type) => type.kind === "work")?.code ?? active.types[0]?.code ?? "");
  const [last, setLast] = useState(day);
  const [mode, setMode] = useState<"replace" | "add">("replace");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [note, setNote] = useState("");
  const [swap, setSwap] = useState<"none" | "took" | "gave">("none");
  const [counterpart, setCounterpart] = useState("");
  const [dayNote, setDayNote] = useState(data?.note?.text ?? "");
  const [reminder, setReminder] = useState(data?.note?.reminder_time ?? "");
  const [savedNote, setSavedNote] = useState(false);

  const shown = (data?.shifts ?? []).filter((s) => s.kind !== "off" || s.source === "override");
  const chosen = active.types.find((type) => type.code === code);
  const timed = chosen ? TIMED_KINDS.includes(chosen.kind) || chosen.kind === "leave" : false;
  const title = capitalize(dayLabel(day, lang, { weekday: "long", day: "numeric", month: "long", year: "numeric" }));

  async function apply() {
    if (!code) return;
    const done = await actions.run(() =>
      shiftApi.addOverrides(active.id, {
        first: day,
        last: last > day ? last : day,
        code,
        mode,
        start: start && end ? start : null,
        end: start && end ? end : null,
        note,
        swap: swap === "none" ? null : swap,
        counterpart: swap === "none" ? "" : counterpart,
      }),
    );
    if (done) onClose();
  }

  async function restore() {
    const done = await actions.run(() => shiftApi.clearDay(active.id, day));
    if (done) onClose();
  }

  async function saveNote() {
    const done = await actions.run(() => shiftApi.saveNote(day, dayNote, dayNote && reminder ? reminder : null));
    if (done) setSavedNote(true);
  }

  return (
    <Modal title={title} onClose={onClose}>
      <div className="space-y-5">
        {data?.holidays.map((h) => (
          <p key={h.region + h.name_en} className="text-[13px] text-warm">
            {lang === "pl" ? h.name_pl : h.name_en}
          </p>
        ))}

        <section className="space-y-2" aria-label={t("sh.day.now")}>
          {shown.length === 0 && <p className="text-[13px] text-text-dim">{t("sh.day.empty")}</p>}
          {shown.map((s, i) => (
            <div key={`${s.calendar_id}-${s.code}-${i}`} className="flex items-center gap-3 rounded-lg border border-line p-2.5">
              <CodeBadge code={s.code} color={s.color} />
              <div className="min-w-0 flex-1">
                <div className="text-[14px] font-medium">
                  {s.name} <span className="text-text-dim">{hours(s, tz, lang)}</span>
                </div>
                <div className="truncate text-[12px] text-text-dim">
                  {[
                    calendars.length > 1 ? names.get(s.calendar_id) : "",
                    kindLabel(s.kind, t),
                    s.worked_minutes ? minutesLabel(s.worked_minutes, lang) : "",
                    s.source === "override" ? (s.mode === "add" ? t("sh.day.extra") : t("sh.day.changed")) : t("sh.day.fromPattern"),
                    s.swap ? `${s.swap === "took" ? t("sh.swap.took") : t("sh.swap.gave")} ${s.counterpart}` : "",
                    s.note,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </div>
              </div>
              {s.override_id && (
                <button type="button" className="icon-btn" title={t("sh.day.removeChange")} aria-label={t("sh.day.removeChange")} onClick={() => actions.run(() => shiftApi.deleteOverride(s.override_id!)).then((ok) => ok && onClose())}>
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </div>
          ))}
          {data?.shifts.some((s) => s.calendar_id === active.id && s.source === "override") && (
            <button type="button" className="btn-ghost px-3 py-1.5 text-[12.5px]" onClick={restore}>
              <RotateCcw className="h-4 w-4" /> {t("sh.day.restore")}
            </button>
          )}
        </section>

        <section className="space-y-3 border-t border-line pt-4">
          <h3 className="card-title">{t("sh.day.set", { calendar: active.name })}</h3>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label={t("sh.day.set", { calendar: active.name })}>
            {active.types.map((type) => (
              <button
                key={type.id}
                type="button"
                aria-pressed={code === type.code}
                onClick={() => setCode(type.code)}
                className={`flex items-center gap-1.5 rounded-lg border px-2 py-1 text-[13px] ${code === type.code ? "border-glow bg-accent/20" : "border-line hover:border-line-strong"}`}
              >
                <CodeBadge code={type.code} color={type.color} size="sm" /> {type.name}
              </button>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label={t("sh.day.until")} hint={t("sh.day.untilHint")}>
              <input className="input" type="date" min={day} value={last} onChange={(e) => setLast(e.target.value || day)} />
            </Field>
            <Group label={t("sh.day.mode")}>
              <Choice
                value={mode}
                onChange={setMode}
                options={[
                  { id: "replace", label: t("sh.day.mode.replace") },
                  { id: "add", label: t("sh.day.mode.add") },
                ]}
              />
            </Group>
          </div>
          {timed && (
            <div className="grid grid-cols-2 gap-3">
              <Field label={t("sh.day.customStart")} hint={chosen?.start ? t("sh.day.defaultTimes", { hours: `${chosen.start}–${chosen.end}` }) : t("sh.day.partLeave")}>
                <input className="input" type="time" value={start} onChange={(e) => setStart(e.target.value)} />
              </Field>
              <Field label={t("sh.day.customEnd")}>
                <input className="input" type="time" value={end} onChange={(e) => setEnd(e.target.value)} />
              </Field>
            </div>
          )}
          <Field label={t("sh.day.changeNote")}>
            <input className="input" value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} />
          </Field>
          <Group label={t("sh.swap")}>
            <div className="flex flex-wrap items-center gap-2">
              <Choice
                value={swap}
                onChange={setSwap}
                options={[
                  { id: "none", label: t("sh.swap.none") },
                  { id: "took", label: t("sh.swap.took") },
                  { id: "gave", label: t("sh.swap.gave") },
                ]}
              />
              {swap !== "none" && (
                <input className="input max-w-[200px]" placeholder={t("sh.swap.who")} aria-label={t("sh.swap.who")} value={counterpart} onChange={(e) => setCounterpart(e.target.value)} />
              )}
            </div>
          </Group>
          <ErrorText>{actions.error}</ErrorText>
          <button type="button" className="btn-primary" disabled={!code || actions.pending} onClick={apply}>
            <ArrowLeftRight className="h-4 w-4" /> {t("sh.day.apply")}
          </button>
        </section>

        <section className="space-y-3 border-t border-line pt-4">
          <h3 className="card-title">{t("sh.note")}</h3>
          <textarea className="input min-h-[70px]" value={dayNote} maxLength={5000} aria-label={t("sh.note")} onChange={(e) => (setDayNote(e.target.value), setSavedNote(false))} />
          <div className="flex items-end gap-3">
            <Field label={t("sh.note.reminder")}>
              <input className="input" type="time" value={reminder} onChange={(e) => (setReminder(e.target.value), setSavedNote(false))} />
            </Field>
            <button type="button" className="btn-ghost" disabled={actions.pending} onClick={saveNote}>
              {savedNote ? t("common.saved") : t("common.save")}
            </button>
          </div>
        </section>
      </div>
    </Modal>
  );
}
