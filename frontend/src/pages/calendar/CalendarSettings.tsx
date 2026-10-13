import { ArrowLeft, Copy, Download, KeyRound, Link2, Link2Off, Plus, RefreshCw, RotateCcw, Trash2, Undo2, Upload } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { Choice, ErrorText, Field, Group, Section, TimezoneOptions, Toggle } from "../../components/Form";
import { formatShortDate, formatTime } from "../../lib/format";
import { calApi, useCalActions, useCalHistory, useCaldavInfo, useCalendarsList, useCategories, useTemplates, useTrash, type CalendarRow } from "../../lib/calendar";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import { useUpdateSettings } from "../../lib/queries";
import type { Settings } from "../../lib/types";

export function CalendarSettings({ settings }: { settings: Settings }) {
  const t = useT();
  const tz = settings["location.timezone"];
  return (
    <div className="space-y-4 px-4 pb-24 md:px-6">
      <div className="flex items-center gap-3">
        <Link to="/kalendarz" className="icon-btn" aria-label={t("cal.back")}>
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <h1 className="font-display text-[28px] font-light tracking-[0.12em] uppercase">{t("cal.settings")}</h1>
      </div>
      <div className="grid items-start gap-4 xl:grid-cols-2">
        <div className="space-y-4">
          <CalendarsSection />
          <SubscriptionsSection tz={tz} />
          <PhoneSection tz={tz} />
        </div>
        <div className="space-y-4">
          <PreferencesSection settings={settings} />
          <CategoriesSection />
          <TemplatesSection />
          <TrashSection tz={tz} />
          <HistorySection tz={tz} />
        </div>
      </div>
    </div>
  );
}

function CalendarItem({ calendar }: { calendar: CalendarRow }) {
  const t = useT();
  const actions = useCalActions();
  const [name, setName] = useState(calendar.name);
  const [group, setGroup] = useState(calendar.group_name ?? "");
  const [reminders, setReminders] = useState(calendar.default_reminders.join(", "));
  const [imported, setImported] = useState<string | null>(null);
  const shareUrl = calendar.share_token ? `${window.location.origin}/ics/cal/${calendar.share_token}.ics` : null;

  async function importFile(file: File) {
    setImported(null);
    const result = await actions.run(async () => calApi.importIcs(calendar.id, await file.text()));
    if (result) setImported(t("cal.import.done", { n: result.events, skipped: result.skipped }));
  }

  return (
    <li className="space-y-2 rounded-xl border border-line p-3" data-testid={`calendar-${calendar.id}`}>
      <div className="flex flex-wrap items-center gap-2">
        <input type="color" className="h-8 w-10 rounded border border-line bg-transparent" aria-label={t("cal.color")} value={calendar.color} onChange={(e) => actions.run(() => calApi.patchCalendar(calendar.id, { color: e.target.value }))} />
        <input className="input min-w-0 flex-1" aria-label={t("cal.name")} value={name} onChange={(e) => setName(e.target.value)} onBlur={() => name.trim() && name !== calendar.name && actions.run(() => calApi.patchCalendar(calendar.id, { name: name.trim() }))} />
        <input className="input w-28" aria-label={t("cal.group")} placeholder={t("cal.group")} value={group} maxLength={40} onChange={(e) => setGroup(e.target.value)} onBlur={() => group !== (calendar.group_name ?? "") && actions.run(() => calApi.patchCalendar(calendar.id, { group_name: group.trim() }))} />
        {calendar.kind === "subscription" && <span className="chip border-line text-text-dim">{t("cal.subscription")}</span>}
        <button
          type="button"
          className="icon-btn"
          aria-label={t("cal.deleteCalendar")}
          title={t("cal.deleteCalendar")}
          onClick={() => window.confirm(t("cal.deleteCalendarConfirm", { name: calendar.name })) && actions.run(() => calApi.deleteCalendar(calendar.id))}
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <Toggle label={t("cal.onPhone")} checked={calendar.caldav} onChange={(v) => actions.run(() => calApi.patchCalendar(calendar.id, { caldav: v }))} />
        <Toggle label={t("cal.visible")} checked={calendar.visible} onChange={(v) => actions.run(() => calApi.patchCalendar(calendar.id, { visible: v }))} />
        {calendar.kind === "local" && (
          <label className="flex items-center gap-2 text-[12.5px] text-text-dim">
            {t("cal.defaultReminders")}
            <input
              className="input w-28 py-1"
              value={reminders}
              placeholder="30, 1440"
              onChange={(e) => setReminders(e.target.value)}
              onBlur={() => {
                const list = reminders.split(/[ ,;]+/).filter(Boolean).map(Number).filter((n) => Number.isInteger(n) && n >= 0);
                void actions.run(() => calApi.patchCalendar(calendar.id, { default_reminders: list }));
              }}
            />
          </label>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        <a className="btn-ghost px-3 py-1.5 text-[12.5px]" href={`/api/calendar/calendars/${calendar.id}/export.ics`} download>
          <Download className="h-4 w-4" /> {t("cal.export")}
        </a>
        {calendar.kind === "local" && (
          <label className="btn-ghost cursor-pointer px-3 py-1.5 text-[12.5px]">
            <Upload className="h-4 w-4" /> {t("cal.import")}
            <input
              type="file"
              accept=".ics,text/calendar"
              className="sr-only"
              onChange={(e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (file) void importFile(file);
              }}
            />
          </label>
        )}
        {calendar.kind === "local" && (
          <label className="btn-ghost cursor-pointer px-3 py-1.5 text-[12.5px]">
            <Upload className="h-4 w-4" /> {t("cal.importCsv")}
            <input
              type="file"
              accept=".csv,text/csv"
              className="sr-only"
              onChange={(e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file) return;
                void file.text().then((text) => actions.run(() => calApi.importCsv(calendar.id, text)));
              }}
            />
          </label>
        )}
        {shareUrl ? (
          <button type="button" className="btn-ghost px-3 py-1.5 text-[12.5px]" onClick={() => actions.run(() => calApi.share(calendar.id, false))}>
            <Link2Off className="h-4 w-4" /> {t("cal.share.off")}
          </button>
        ) : (
          <button type="button" className="btn-ghost px-3 py-1.5 text-[12.5px]" onClick={() => actions.run(() => calApi.share(calendar.id, true))}>
            <Link2 className="h-4 w-4" /> {t("cal.share.on")}
          </button>
        )}
      </div>
      {shareUrl && (
        <div className="flex flex-wrap items-center gap-2 text-[12.5px] text-text-dim">
          {t("cal.share.mode")}:
          <Choice
            value={calendar.share_mode}
            onChange={(mode) => actions.run(() => calApi.patchCalendar(calendar.id, { share_mode: mode }))}
            options={[
              { id: "details", label: t("cal.share.details") },
              { id: "busy", label: t("cal.share.busy") },
            ]}
          />
        </div>
      )}
      {shareUrl && (
        <div className="flex gap-2">
          <input className="input font-mono text-[11.5px]" readOnly value={shareUrl} aria-label={t("cal.share.link")} onFocus={(e) => e.target.select()} />
          <button type="button" className="icon-btn h-[38px] w-[38px] shrink-0" aria-label={t("cal.share.copy")} onClick={() => navigator.clipboard?.writeText(shareUrl).catch(() => undefined)}>
            <Copy className="h-4 w-4" />
          </button>
        </div>
      )}
      {calendar.last_error && <p className="text-[12px] text-warm">{calendar.last_error}</p>}
      {imported && <p className="text-[12px] text-ok">{imported}</p>}
      <ErrorText>{actions.error}</ErrorText>
    </li>
  );
}

function CalendarsSection() {
  const t = useT();
  const calendars = useCalendarsList().data ?? [];
  const actions = useCalActions();
  const [name, setName] = useState("");
  const [color, setColor] = useState("#f59e0b");
  return (
    <Section title={t("cal.calendars")} note={t("cal.calendarsNote")}>
      <ul className="space-y-2">
        {calendars.map((c) => (
          <CalendarItem key={c.id} calendar={c} />
        ))}
      </ul>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await actions.run(() => calApi.createCalendar({ name: name.trim(), color }))) setName("");
        }}
      >
        <Field label={t("cal.newCalendar")}>
          <input className="input" value={name} maxLength={80} placeholder={t("cal.newCalendarPlaceholder")} onChange={(e) => setName(e.target.value)} />
        </Field>
        <input type="color" className="mb-1 h-9 w-11 rounded border border-line bg-transparent" aria-label={t("cal.color")} value={color} onChange={(e) => setColor(e.target.value)} />
        <button type="submit" className="btn-primary" disabled={!name.trim()}>
          <Plus className="h-4 w-4" /> {t("common.add")}
        </button>
      </form>
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}

function SubscriptionsSection({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const calendars = (useCalendarsList().data ?? []).filter((c) => c.kind === "subscription");
  const actions = useCalActions();
  const [url, setUrl] = useState("");
  const [name, setName] = useState("");
  return (
    <Section title={t("cal.subscriptions")} note={t("cal.subscriptionsNote")}>
      <form
        className="grid gap-2 sm:grid-cols-[1fr_160px_auto]"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await actions.run(() => calApi.subscribe({ url: url.trim(), name: name.trim() || undefined }))) {
            setUrl("");
            setName("");
          }
        }}
      >
        <input className="input" type="url" required placeholder="webcal://… / https://….ics" aria-label={t("cal.subscriptionUrl")} value={url} onChange={(e) => setUrl(e.target.value)} />
        <input className="input" placeholder={t("cal.name")} aria-label={t("cal.name")} value={name} onChange={(e) => setName(e.target.value)} />
        <button type="submit" className="btn-primary" disabled={!url.trim() || actions.pending}>
          {t("cal.subscribe")}
        </button>
      </form>
      <ul className="space-y-1.5">
        {calendars.map((c) => (
          <li key={c.id} className="flex items-center gap-2 text-[12.5px]">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: c.color }} />
            <span className="flex-1 truncate">{c.name}</span>
            <span className="text-text-dim">{c.last_refresh ? `${formatShortDate(c.last_refresh, tz, lang)} ${formatTime(c.last_refresh, tz, lang)}` : "—"}</span>
            <button type="button" className="icon-btn" aria-label={t("cal.refresh")} title={t("cal.refresh")} onClick={() => actions.run(() => calApi.refresh(c.id))}>
              <RefreshCw className="h-4 w-4" />
            </button>
          </li>
        ))}
      </ul>
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}

function PhoneSection({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const info = useCaldavInfo().data;
  const actions = useCalActions();
  const [device, setDevice] = useState(t("cal.phone.defaultName"));
  const [created, setCreated] = useState<{ username: string; password: string } | null>(null);
  const local = ["127.0.0.1", "localhost"].includes(window.location.hostname);
  return (
    <Section title={t("cal.phone")} note={t("cal.phone.note")}>
      {info && (
        <dl className="grid grid-cols-[110px_1fr] gap-x-3 gap-y-1 text-[13px]">
          <dt className="text-text-dim">{t("cal.phone.server")}</dt>
          <dd className="font-mono break-all">{info.url}</dd>
          <dt className="text-text-dim">{t("cal.phone.user")}</dt>
          <dd className="font-mono">{info.username}</dd>
        </dl>
      )}
      {local && <p className="text-[12px] text-warm">{t("cal.phone.local")}</p>}
      <ol className="list-decimal space-y-1 pl-5 text-[12.5px] text-text-dim">
        <li>{t("cal.phone.step1")}</li>
        <li>{t("cal.phone.android")}</li>
        <li>{t("cal.phone.iphone")}</li>
      </ol>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          const result = await actions.run(() => calApi.createAppPassword(device.trim()));
          if (result) setCreated(result);
        }}
      >
        <Field label={t("cal.phone.device")}>
          <input className="input" value={device} maxLength={60} onChange={(e) => setDevice(e.target.value)} />
        </Field>
        <button type="submit" className="btn-primary" disabled={!device.trim()}>
          <KeyRound className="h-4 w-4" /> {t("cal.phone.create")}
        </button>
      </form>
      {created && (
        <div className="rounded-lg border border-ok/50 bg-ok/10 p-3 text-[13px]" data-testid="app-password">
          {t("cal.phone.once")}
          <div className="mt-1 font-mono text-[16px] tracking-wider">{created.password}</div>
        </div>
      )}
      <ul className="space-y-1.5">
        {info?.passwords.map((p) => (
          <li key={p.id} className="flex items-center gap-2 text-[12.5px]">
            <KeyRound className="h-3.5 w-3.5 text-text-dim" />
            <span className="flex-1 truncate">{p.name}</span>
            <span className="text-text-dim">
              {p.last_used_at ? t("cal.phone.used", { when: `${formatShortDate(p.last_used_at, tz, lang)} ${formatTime(p.last_used_at, tz, lang)}` }) : t("cal.phone.unused")}
            </span>
            <button type="button" className="btn-ghost px-2 py-1 text-[12px]" onClick={() => actions.run(() => calApi.deleteAppPassword(p.id))}>
              {t("cal.phone.revoke")}
            </button>
          </li>
        ))}
      </ul>
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}

function PreferencesSection({ settings }: { settings: Settings }) {
  const t = useT();
  const update = useUpdateSettings();
  const [second, setSecond] = useState(settings["calendar.second_timezone"]);
  const [sleep, setSleep] = useState(settings["calendar.sleep_after_night"]);
  const [error, setError] = useState<string | null>(null);
  const save = (changes: Partial<Settings>) => update.mutateAsync(changes).then(() => setError(null), (e: Error) => setError(e.message));
  const regions = settings["calendar.holidays"];
  return (
    <Section title={t("cal.prefs")}>
      <Group label={t("cal.prefs.weekStart")}>
        <Choice value={settings["calendar.week_start"]} onChange={(v) => save({ "calendar.week_start": v })} options={[{ id: "monday", label: t("cal.prefs.monday") }, { id: "sunday", label: t("cal.prefs.sunday") }]} />
      </Group>
      <div className="grid gap-3 sm:grid-cols-[1fr_160px]">
        <Field label={t("cal.prefs.defaultView")}>
          <select className="input" value={settings["calendar.default_view"]} onChange={(e) => save({ "calendar.default_view": e.target.value as Settings["calendar.default_view"] })}>
            {(["day", "3days", "week", "workweek", "month", "year", "agenda"] as const).map((v) => (
              <option key={v} value={v}>
                {v === "3days" ? t("cal.view.ndays", { n: settings["calendar.days_count"] }) : t(`cal.view.${v}` as TranslationKey)}
              </option>
            ))}
          </select>
        </Field>
        <Field label={t("cal.daysCount")}>
          <input
            className="input"
            type="number"
            min={2}
            max={14}
            defaultValue={settings["calendar.days_count"]}
            onBlur={(e) => Number(e.target.value) !== settings["calendar.days_count"] && save({ "calendar.days_count": Number(e.target.value) })}
          />
        </Field>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={t("cal.prefs.secondTz")} hint={t("cal.prefs.secondTzHint")}>
          <input className="input" list="pref-zones" value={second} placeholder="Europe/Warsaw" onChange={(e) => setSecond(e.target.value)} onBlur={() => save({ "calendar.second_timezone": second.trim() })} />
          <TimezoneOptions id="pref-zones" />
        </Field>
        <Field label={t("cal.prefs.sleep")} hint={t("cal.prefs.sleepHint")}>
          <input className="input" value={sleep} placeholder="08:00-15:00" onChange={(e) => setSleep(e.target.value)} onBlur={() => save({ "calendar.sleep_after_night": sleep.trim() })} />
        </Field>
      </div>
      <Toggle label={t("cal.prefs.weekNumbers")} checked={settings["calendar.week_numbers"]} onChange={(v) => save({ "calendar.week_numbers": v })} />
      <Toggle label={t("cal.layer.shifts")} checked={settings["calendar.show_shifts"]} onChange={(v) => save({ "calendar.show_shifts": v })} />
      <Toggle label={t("cal.prefs.reminders")} checked={settings["notify.event_reminders"]} onChange={(v) => save({ "notify.event_reminders": v })} />
      <Group label={t("cal.layer.holidays")}>
        <div className="flex flex-wrap gap-4">
          {(["england-and-wales", "poland"] as const).map((region) => (
            <Toggle
              key={region}
              label={t(`cal.holidays.${region}` as TranslationKey)}
              checked={regions.includes(region)}
              onChange={(v) => save({ "calendar.holidays": v ? [...regions, region] : regions.filter((r) => r !== region) })}
            />
          ))}
        </div>
      </Group>
      <ErrorText>{error}</ErrorText>
    </Section>
  );
}

function CategoriesSection() {
  const t = useT();
  const categories = useCategories().data ?? [];
  const actions = useCalActions();
  const [name, setName] = useState("");
  const [color, setColor] = useState("#22c55e");
  const [icon, setIcon] = useState("");
  return (
    <Section title={t("cal.categories")} note={t("cal.categoriesNote")}>
      <ul className="flex flex-wrap gap-1.5">
        {categories.map((c) => (
          <li key={c.id} className="chip gap-1.5 border-line text-text normal-case">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: c.color }} />
            {c.icon} {c.name}
            <button type="button" aria-label={t("common.remove")} onClick={() => window.confirm(t("cal.deleteCategory", { name: c.name })) && actions.run(() => calApi.deleteCategory(c.id))}>
              <Trash2 className="h-3 w-3" />
            </button>
          </li>
        ))}
      </ul>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await actions.run(() => calApi.saveCategory({ name: name.trim(), color, icon }))) setName("");
        }}
      >
        <input className="input w-44" placeholder={t("cal.name")} aria-label={t("cal.categoryName")} value={name} onChange={(e) => setName(e.target.value)} />
        <input className="input w-16 text-center" placeholder="🏋️" aria-label={t("sh.type.icon")} value={icon} maxLength={4} onChange={(e) => setIcon(e.target.value)} />
        <input type="color" className="mb-0.5 h-9 w-11 rounded border border-line bg-transparent" aria-label={t("cal.color")} value={color} onChange={(e) => setColor(e.target.value)} />
        <button type="submit" className="btn-ghost" disabled={!name.trim()}>
          <Plus className="h-4 w-4" /> {t("common.add")}
        </button>
      </form>
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}

function TemplatesSection() {
  const t = useT();
  const templates = useTemplates().data ?? [];
  const categories = useCategories().data ?? [];
  const actions = useCalActions();
  const [name, setName] = useState("");
  const [minutes, setMinutes] = useState(60);
  const [category, setCategory] = useState<number | null>(null);
  const [reminder, setReminder] = useState<number | null>(30);
  return (
    <Section title={t("cal.templates")} note={t("cal.templatesNote")}>
      <ul className="space-y-1">
        {templates.map((tpl) => (
          <li key={tpl.id} className="flex items-center gap-2 text-[13px]">
            <span className="flex-1">
              {tpl.name} <span className="text-text-dim">· {tpl.data.duration_minutes ?? 60} min</span>
            </span>
            <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => actions.run(() => calApi.deleteTemplate(tpl.id))}>
              <Trash2 className="h-4 w-4" />
            </button>
          </li>
        ))}
      </ul>
      <form
        className="grid gap-2 sm:grid-cols-[1fr_90px_1fr_90px_auto]"
        onSubmit={async (e) => {
          e.preventDefault();
          const data = { summary: name.trim(), duration_minutes: minutes, category_id: category, reminders: reminder !== null ? [{ minutes: reminder }] : [] };
          if (await actions.run(() => calApi.saveTemplate({ name: name.trim(), data }))) setName("");
        }}
      >
        <input className="input" placeholder={t("cal.templateName")} aria-label={t("cal.templateName")} value={name} onChange={(e) => setName(e.target.value)} />
        <input className="input" type="number" min={5} step={5} aria-label={t("cal.templateMinutes")} value={minutes} onChange={(e) => setMinutes(Number(e.target.value) || 60)} />
        <select className="input" aria-label={t("cal.category")} value={category ?? ""} onChange={(e) => setCategory(e.target.value ? Number(e.target.value) : null)}>
          <option value="">{t("cal.noCategory")}</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <input className="input" type="number" min={0} aria-label={t("cal.templateReminder")} placeholder="30" value={reminder ?? ""} onChange={(e) => setReminder(e.target.value === "" ? null : Number(e.target.value))} />
        <button type="submit" className="btn-ghost" disabled={!name.trim()}>
          <Plus className="h-4 w-4" />
        </button>
      </form>
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}

function TrashSection({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const trash = useTrash().data ?? [];
  const actions = useCalActions();
  return (
    <Section title={t("cal.trash")} note={t("cal.trashNote")}>
      {trash.length === 0 && <p className="text-[12.5px] text-text-dim">{t("cal.trashEmpty")}</p>}
      <ul className="space-y-1">
        {trash.map((e) => (
          <li key={e.id} className="flex items-center gap-2 text-[12.5px]">
            <span className="flex-1 truncate">{e.summary}</span>
            <span className="text-text-dim">{formatShortDate(e.deleted_at, tz, lang)}</span>
            <button type="button" className="btn-ghost px-2 py-1 text-[12px]" onClick={() => actions.run(() => calApi.restore(e.id))}>
              <RotateCcw className="h-3.5 w-3.5" /> {t("cal.restore")}
            </button>
          </li>
        ))}
      </ul>
    </Section>
  );
}

function HistorySection({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const history = useCalHistory().data ?? [];
  const actions = useCalActions();
  return (
    <Section title={t("cal.history")}>
      {history.length === 0 && <p className="text-[12.5px] text-text-dim">{t("settings.history.empty")}</p>}
      <ul className="max-h-72 space-y-1 overflow-y-auto" data-testid="calendar-history">
        {history.map((h) => (
          <li key={h.group_id} className="flex items-center gap-2 text-[12.5px]">
            <span className="w-28 shrink-0 text-text-dim">
              {formatShortDate(h.at, tz, lang)} {formatTime(h.at, tz, lang)}
            </span>
            <span className={`flex-1 truncate ${h.undone ? "text-text-mute line-through" : ""}`}>{h.summary}</span>
            {h.source === "telefon" && <span className="chip border-line text-text-dim">{t("cal.fromPhone")}</span>}
            {!h.undone && h.source !== "undo" && (
              <button type="button" className="icon-btn shrink-0" title={t("common.undo")} aria-label={t("common.undo")} onClick={() => actions.run(() => calApi.undo(h.group_id))}>
                <Undo2 className="h-4 w-4" />
              </button>
            )}
          </li>
        ))}
      </ul>
      <ErrorText>{actions.error}</ErrorText>
    </Section>
  );
}
