import { Copy, ExternalLink, Plus, Trash2, TriangleAlert, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { Choice, ErrorText, Field, Group, TimezoneOptions, Toggle } from "../../components/Form";
import { Modal } from "../../components/Modal";
import { Loading } from "../../components/States";
import { formatTime } from "../../lib/format";
import { calApi, instantFor, toLocal, useCalendarsList, useCategories, useEventDetail, useTemplates, type Attendee, type CalendarRow, type Conflict, type EventDetail, type EventInput, type Occurrence } from "../../lib/calendar";
import { MeetingPanel } from "./MeetingPanel";
import { addDays, diffDays, type Day } from "../../lib/days";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import { buildRepeat, parseRepeat, RecurrenceEditor, type Repeat } from "./RecurrenceEditor";

const REMINDER_PRESETS = [0, 5, 10, 15, 30, 60, 120, 1440, 2880, 10080];

export type EditorTarget = { kind: "new"; draft: Partial<EventInput> } | { kind: "edit"; occ: Occurrence };

type Form = EventInput & { repeat: Repeat };

function reminderLabel(minutes: number, t: (k: TranslationKey, v?: Record<string, string | number>) => string): string {
  if (minutes === 0) return t("cal.reminder.atStart");
  if (minutes % 10080 === 0) return t("cal.reminder.weeks", { n: minutes / 10080 });
  if (minutes % 1440 === 0) return t("cal.reminder.days", { n: minutes / 1440 });
  if (minutes % 60 === 0) return t("cal.reminder.hours", { n: minutes / 60 });
  return t("cal.reminder.minutes", { n: minutes });
}

function initialForm(target: EditorTarget, detail: EventDetail | undefined, calendars: CalendarRow[], tz: string): Form | null {
  if (target.kind === "edit" && !detail) return null;
  const writable = calendars.filter((c) => c.kind === "local");
  if (target.kind === "new") {
    const calendar = writable.find((c) => c.id === target.draft.calendar_id) ?? writable[0];
    const start = target.draft.start ?? "";
    const allDay = Boolean(target.draft.all_day);
    return {
      calendar_id: calendar?.id ?? 0,
      summary: "",
      description: "",
      location: "",
      url: "",
      category_id: null,
      color: null,
      status: "confirmed",
      busy: allDay ? "free" : "busy",
      privacy: "default",
      all_day: allDay,
      start,
      end: target.draft.end ?? start,
      tz,
      end_tz: "",
      rrule: null,
      shift_rule: null,
      reminders: (calendar?.default_reminders ?? []).map((minutes) => ({ minutes })),
      attendees: [],
      links: [],
      countdown: false,
      buffer_before: 0,
      buffer_after: 0,
      travel_minutes: 0,
      outdoor: false,
      ...target.draft,
      repeat: parseRepeat(target.draft.rrule ?? null, target.draft.shift_rule ?? null, start.slice(0, 10)),
    };
  }
  const occ = target.occ;
  const d = detail!;
  // Godziny pokazujemy dla klikniętego wystąpienia (seria może zaczynać się dawno temu).
  // Koniec w innej strefie (np. przylot) pokazujemy na zegarze tamtej strefy.
  const endTz = !d.all_day && d.end_tz && d.end_tz !== tz ? d.end_tz : "";
  const start = occ.all_day ? occ.start.slice(0, 10) : toLocal(occ.start, tz);
  const end = occ.all_day ? occ.end.slice(0, 10) : toLocal(occ.end, endTz || tz);
  return {
    calendar_id: d.calendar_id,
    summary: d.summary,
    description: d.description,
    location: d.location,
    url: d.url,
    category_id: d.category_id,
    color: d.color,
    status: d.status,
    busy: d.busy,
    privacy: d.privacy,
    all_day: d.all_day,
    start,
    end,
    tz, // godziny w formularzu są w strefie widoku
    end_tz: endTz,
    rrule: d.rrule,
    shift_rule: d.shift_rule,
    reminders: d.reminders,
    attendees: d.attendees,
    links: d.links,
    countdown: d.countdown,
    buffer_before: d.buffer_before,
    buffer_after: d.buffer_after,
    travel_minutes: d.travel_minutes,
    outdoor: d.outdoor,
    repeat: parseRepeat(d.rrule, d.shift_rule, start.slice(0, 10)),
  };
}

type Props = {
  target: EditorTarget;
  tz: string;
  conflicts?: Conflict[];
  onClose: () => void;
  onSave: (target: EditorTarget, values: Partial<EventInput>) => Promise<boolean>;
  onDelete: (occ: Occurrence) => Promise<boolean>;
  onDuplicate: (draft: Partial<EventInput>) => void;
  error?: string | null;
  pending?: boolean;
};

export function EventEditor({ target, tz, conflicts, onClose, onSave, onDelete, onDuplicate, error, pending }: Props) {
  const t = useT();
  const lang = useLang();
  const calendars = useCalendarsList().data ?? [];
  const categories = useCategories().data ?? [];
  const templates = useTemplates().data ?? [];
  const detail = useEventDetail(target.kind === "edit" ? target.occ.id : null).data;
  const initial = useMemo(() => initialForm(target, detail, calendars, tz), [target, detail, calendars.length, tz]);
  const [form, setForm] = useState<Form | null>(initial);
  const [more, setMore] = useState(false);
  const [snoozed, setSnoozed] = useState(false);

  useEffect(() => setForm(initial), [initial]);
  if (!form || !initial) {
    return (
      <Modal title={t("cal.event")} onClose={onClose} wide>
        <Loading />
      </Modal>
    );
  }
  const set = <K extends keyof Form>(key: K, value: Form[K]) => setForm({ ...form, [key]: value });
  const startDay = form.start.slice(0, 10);
  const endDay = form.all_day ? addDays(form.end.slice(0, 10), -1) : form.end.slice(0, 10);
  const readOnly = calendars.find((c) => c.id === form.calendar_id)?.kind === "subscription";

  function setStart(day: Day, time?: string) {
    if (!form) return;
    const oldStart = form.start;
    const next = form.all_day ? day : `${day}T${time ?? form.start.slice(11, 16)}:00`;
    // Przesunięcie początku przesuwa koniec o tyle samo (jak w każdym kalendarzu).
    const shift = form.all_day ? diffDays(day, oldStart.slice(0, 10)) : (Date.parse(`${next}Z`) - Date.parse(`${oldStart}Z`)) / 60_000;
    const end = form.all_day ? addDays(form.end.slice(0, 10), shift) : new Date(Date.parse(`${form.end}Z`) + shift * 60_000).toISOString().slice(0, 19);
    setForm({ ...form, start: next, end });
  }

  /** Zmiana strefy końca nie przesuwa chwili końca, tylko pokazuje ją na innym zegarze. */
  function setEndTz(zone: string) {
    if (!form || form.all_day) return;
    const next = zone.trim();
    const valid = !next || (typeof Intl.supportedValuesOf !== "function" || Intl.supportedValuesOf("timeZone").includes(next) || next === "UTC");
    if (!valid) return setForm({ ...form, end_tz: next });
    const from = form.end_tz && form.end_tz !== form.tz ? form.end_tz : form.tz;
    const to = next || form.tz;
    const moment = instantFor(form.end.slice(0, 10), Number(form.end.slice(11, 13)) * 60 + Number(form.end.slice(14, 16)), from);
    setForm({ ...form, end_tz: next === form.tz ? "" : next, end: toLocal(moment.toISOString(), to) });
  }

  function toggleAllDay(allDay: boolean) {
    if (!form) return;
    if (allDay) setForm({ ...form, all_day: true, start: startDay, end: addDays(endDay < startDay ? startDay : endDay, 1), busy: "free" });
    else setForm({ ...form, all_day: false, start: `${startDay}T09:00:00`, end: `${startDay}T10:00:00`, busy: "busy" });
  }

  function applyTemplate(id: number) {
    const template = templates.find((x) => x.id === id);
    if (!template || !form) return;
    const minutes = template.data.duration_minutes ?? 60;
    const end = form.all_day ? form.end : new Date(Date.parse(`${form.start}Z`) + minutes * 60_000).toISOString().slice(0, 19);
    setForm({ ...form, ...template.data, end, summary: template.data.summary ?? template.name } as Form);
  }

  function values(): Partial<EventInput> {
    const { repeat, ...rest } = form!;
    const out: Partial<EventInput> = { ...rest, links: rest.links.filter((l) => l.url.trim()), ...buildRepeat(repeat, startDay, form!.all_day) };
    if (target.kind === "new") return out;
    // Do zapisu idą tylko zmienione pola (żeby np. zmiana tytułu nie ruszała godzin serii).
    const { repeat: initialRepeat, ...base } = initial!;
    const before: Partial<EventInput> = { ...base, ...buildRepeat(initialRepeat, initial!.start.slice(0, 10), initial!.all_day) };
    const changed: Partial<EventInput> = {};
    for (const key of Object.keys(out) as (keyof EventInput)[]) {
      if (JSON.stringify(out[key]) !== JSON.stringify(before[key])) (changed as Record<string, unknown>)[key] = out[key];
    }
    if ("start" in changed || "end" in changed || "all_day" in changed || "end_tz" in changed) Object.assign(changed, { start: out.start, end: out.end, all_day: out.all_day, tz: out.tz, end_tz: out.end_tz });
    return changed;
  }

  async function save() {
    if (await onSave(target, values())) onClose();
  }

  const people = form.attendees;
  const links = form.links;
  const setLink = (i: number, patch: Partial<{ title: string; url: string }>) => set("links", links.map((l, j) => (j === i ? { ...l, ...patch } : l)));
  const setPerson = (i: number, patch: Partial<Attendee>) => set("attendees", people.map((p, j) => (j === i ? { ...p, ...patch } : p)));

  return (
    <Modal title={target.kind === "new" ? t("cal.newEvent") : t("cal.event")} onClose={onClose} wide>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          void save();
        }}
      >
        {readOnly && <p className="text-[12.5px] text-warm">{t("cal.readOnly")}</p>}
        {conflicts && conflicts.length > 0 && (
          <div className="flex gap-2 rounded-lg border border-warm/50 bg-warm/10 p-2.5 text-[12.5px]" role="status">
            <TriangleAlert className="h-4 w-4 shrink-0 text-warm" />
            <div>
              {t("cal.conflictWith")}{" "}
              {conflicts.map((c) => `${c.title} (${formatTime(c.start, tz, lang)}–${formatTime(c.end, tz, lang)})`).join(", ")}
            </div>
          </div>
        )}
        <div className="flex gap-2">
          <input className="input text-[16px] font-medium" placeholder={t("cal.title")} aria-label={t("cal.title")} value={form.summary} autoFocus maxLength={500} onChange={(e) => set("summary", e.target.value)} />
          {target.kind === "new" && templates.length > 0 && (
            <select className="input w-auto" aria-label={t("cal.template")} value="" onChange={(e) => e.target.value && applyTemplate(Number(e.target.value))}>
              <option value="">{t("cal.template")}</option>
              {templates.map((tpl) => (
                <option key={tpl.id} value={tpl.id}>
                  {tpl.name}
                </option>
              ))}
            </select>
          )}
        </div>

        <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
          <Field label={t("cal.start")}>
            <div className="flex gap-1.5">
              <input className="input" type="date" value={startDay} onChange={(e) => e.target.value && setStart(e.target.value)} />
              {!form.all_day && <input className="input w-[124px]" type="time" aria-label={t("cal.startTime")} value={form.start.slice(11, 16)} onChange={(e) => e.target.value && setStart(startDay, e.target.value)} />}
            </div>
          </Field>
          <Field label={form.end_tz && !form.all_day ? `${t("cal.end")} (${form.end_tz})` : t("cal.end")}>
            <div className="flex gap-1.5">
              <input
                className="input"
                type="date"
                value={endDay}
                min={startDay}
                onChange={(e) => e.target.value && set("end", form.all_day ? addDays(e.target.value, 1) : `${e.target.value}T${form.end.slice(11, 16)}:00`)}
              />
              {!form.all_day && <input className="input w-[124px]" type="time" aria-label={t("cal.endTime")} value={form.end.slice(11, 16)} onChange={(e) => e.target.value && set("end", `${endDay}T${e.target.value}:00`)} />}
            </div>
          </Field>
          <div className="flex items-end pb-2">
            <Toggle label={t("cal.allDay")} checked={form.all_day} onChange={toggleAllDay} />
          </div>
        </div>

        <RecurrenceEditor value={form.repeat} onChange={(repeat) => set("repeat", repeat)} start={startDay} />

        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("cal.calendar")}>
            <select className="input" value={form.calendar_id} onChange={(e) => set("calendar_id", Number(e.target.value))}>
              {calendars
                .filter((c) => c.kind === "local")
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
            </select>
          </Field>
          <Field label={t("cal.category")}>
            <select className="input" value={form.category_id ?? ""} onChange={(e) => set("category_id", e.target.value ? Number(e.target.value) : null)}>
              <option value="">{t("cal.noCategory")}</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.icon} {c.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("cal.location")}>
            <input className="input" value={form.location} maxLength={500} onChange={(e) => set("location", e.target.value)} />
          </Field>
          <Field label={t("cal.url")}>
            <input className="input" value={form.url} maxLength={1000} placeholder="https://meet.google.com/…" onChange={(e) => set("url", e.target.value)} />
          </Field>
        </div>
        <Field label={t("cal.description")}>
          <textarea className="input min-h-[80px]" value={form.description} onChange={(e) => set("description", e.target.value)} />
        </Field>

        <Group label={t("cal.reminders")}>
          <div className="flex flex-wrap items-center gap-1.5">
            {form.reminders.map((r) => (
              <span key={r.minutes} className="chip gap-1 border-line text-text normal-case">
                {reminderLabel(r.minutes, t)}
                <button type="button" aria-label={t("common.remove")} onClick={() => set("reminders", form.reminders.filter((x) => x.minutes !== r.minutes))}>
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
            <select
              className="input w-auto py-1"
              aria-label={t("cal.addReminder")}
              value=""
              onChange={(e) => e.target.value && set("reminders", [...form.reminders, { minutes: Number(e.target.value) }].sort((a, b) => a.minutes - b.minutes))}
            >
              <option value="">+ {t("cal.addReminder")}</option>
              {REMINDER_PRESETS.filter((m) => !form.reminders.some((r) => r.minutes === m)).map((m) => (
                <option key={m} value={m}>
                  {reminderLabel(m, t)}
                </option>
              ))}
            </select>
          </div>
        </Group>

        <button type="button" className="text-[12.5px] text-glow hover:underline" aria-expanded={more} onClick={() => setMore(!more)}>
          {more ? t("cal.less") : t("cal.more_options")}
        </button>
        {more && (
          <div className="space-y-4 rounded-xl border border-line p-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <Group label={t("cal.busy")}>
                <Choice value={form.busy} onChange={(v) => set("busy", v)} options={(["busy", "free", "oof"] as const).map((id) => ({ id, label: t(`cal.busy.${id}`) }))} />
              </Group>
              <Group label={t("cal.privacy")}>
                <Choice value={form.privacy} onChange={(v) => set("privacy", v)} options={(["default", "public", "private"] as const).map((id) => ({ id, label: t(`cal.privacy.${id}`) }))} />
              </Group>
              <Group label={t("cal.status")}>
                <Choice value={form.status === "cancelled" ? "confirmed" : form.status} onChange={(v) => set("status", v)} options={(["confirmed", "tentative"] as const).map((id) => ({ id, label: t(`cal.status.${id}`) }))} />
              </Group>
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <Field label={t("cal.color")}>
                <div className="flex items-center gap-2">
                  <input className="input h-[38px] w-16 p-1" type="color" value={form.color ?? "#2f80ed"} onChange={(e) => set("color", e.target.value)} />
                  {form.color && (
                    <button type="button" className="text-[12px] text-text-dim hover:text-text" onClick={() => set("color", null)}>
                      {t("cal.colorDefault")}
                    </button>
                  )}
                </div>
              </Field>
              <Field label={t("cal.bufferBefore")}>
                <input className="input" type="number" min={0} max={720} value={form.buffer_before} onChange={(e) => set("buffer_before", Math.max(0, Number(e.target.value) || 0))} />
              </Field>
              <Field label={t("cal.bufferAfter")}>
                <input className="input" type="number" min={0} max={720} value={form.buffer_after} onChange={(e) => set("buffer_after", Math.max(0, Number(e.target.value) || 0))} />
              </Field>
              <Field label={t("cal.travel")}>
                <input className="input" type="number" min={0} max={720} value={form.travel_minutes} onChange={(e) => set("travel_minutes", Math.max(0, Number(e.target.value) || 0))} />
              </Field>
              <div className="flex items-end gap-3 pb-2">
                <Toggle label={t("cal.countdown")} checked={form.countdown} onChange={(v) => set("countdown", v)} />
                <Toggle label={t("cal.outdoor")} checked={form.outdoor} onChange={(v) => set("outdoor", v)} />
              </div>
            </div>
            {!form.all_day && (
              <Field label={t("cal.endTz")} hint={t("cal.endTzHint", { tz: form.tz })}>
                <input className="input max-w-[260px]" list="cal-zones" value={form.end_tz} placeholder={form.tz} onChange={(e) => setEndTz(e.target.value)} />
                <TimezoneOptions id="cal-zones" />
              </Field>
            )}
            <Group label={t("cal.links")}>
              <div className="space-y-1.5">
                {links.map((l, i) => (
                  <div key={i} className="flex flex-wrap items-center gap-1.5">
                    <input className="input w-40" placeholder={t("cal.linkTitle")} aria-label={t("cal.linkTitle")} value={l.title} maxLength={200} onChange={(e) => setLink(i, { title: e.target.value })} />
                    <input className="input min-w-0 flex-1" placeholder="https://…" aria-label={t("cal.linkUrl")} value={l.url} maxLength={2000} onChange={(e) => setLink(i, { url: e.target.value })} />
                    {/^https?:\/\//.test(l.url) && (
                      <a className="icon-btn" href={l.url} target="_blank" rel="noreferrer noopener" aria-label={t("cal.openLink")}>
                        <ExternalLink className="h-4 w-4" />
                      </a>
                    )}
                    <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => set("links", links.filter((_, j) => j !== i))}>
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
                <button type="button" className="btn-ghost px-3 py-1.5 text-[12.5px]" onClick={() => set("links", [...links, { title: "", url: "" }])}>
                  <Plus className="h-4 w-4" /> {t("cal.addLink")}
                </button>
              </div>
            </Group>
            <Group label={t("cal.attendees")}>
              <div className="space-y-1.5">
                {people.map((p, i) => (
                  <div key={i} className="flex flex-wrap items-center gap-1.5">
                    <input className="input w-40" placeholder={t("cal.personName")} aria-label={t("cal.personName")} value={p.name} onChange={(e) => setPerson(i, { name: e.target.value })} />
                    <input className="input w-56" type="email" placeholder="e-mail" aria-label="e-mail" value={p.email} onChange={(e) => setPerson(i, { email: e.target.value })} />
                    <select className="input w-auto" aria-label={t("cal.response")} value={p.status} onChange={(e) => setPerson(i, { status: e.target.value })}>
                      {["needs-action", "accepted", "tentative", "declined"].map((s) => (
                        <option key={s} value={s}>
                          {t(`cal.rsvp.${s}` as TranslationKey)}
                        </option>
                      ))}
                    </select>
                    <Toggle label={t("cal.optional")} checked={p.optional} onChange={(v) => setPerson(i, { optional: v })} />
                    <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => set("attendees", people.filter((_, j) => j !== i))}>
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
                <button type="button" className="btn-ghost px-3 py-1.5 text-[12.5px]" onClick={() => set("attendees", [...people, { name: "", email: "", status: "needs-action", optional: false, organizer: false }])}>
                  <Plus className="h-4 w-4" /> {t("cal.addPerson")}
                </button>
              </div>
            </Group>
          </div>
        )}

        {target.kind === "edit" && (
          <div className="space-y-3">
            <button
              type="button"
              className="btn-ghost px-3 py-1.5 text-[12.5px]"
              onClick={async () => {
                const saved = await calApi.snooze(target.occ.id, 10, target.occ.recurrence_id);
                if (saved) setSnoozed(true);
              }}
            >
              {snoozed ? t("cal.snoozed") : t("cal.snooze")}
            </button>
            <MeetingPanel eventId={target.occ.master_id || target.occ.id} />
          </div>
        )}

        <ErrorText>{error}</ErrorText>
        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
          <button type="submit" className="btn-primary" disabled={pending || readOnly || !form.summary.trim()}>
            {t("common.save")}
          </button>
          <button type="button" className="btn-ghost" onClick={onClose}>
            {t("common.cancel")}
          </button>
          {target.kind === "edit" && (
            <>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => {
                  const { repeat, ...rest } = form;
                  onDuplicate({ ...rest, ...buildRepeat(repeat, startDay, form.all_day) });
                }}
              >
                <Copy className="h-4 w-4" /> {t("cal.duplicate")}
              </button>
              <button type="button" className="btn-ghost ml-auto text-hot" disabled={readOnly} onClick={async () => (await onDelete(target.occ)) && onClose()}>
                <Trash2 className="h-4 w-4" /> {t("cal.delete")}
              </button>
            </>
          )}
        </div>
      </form>
    </Modal>
  );
}
