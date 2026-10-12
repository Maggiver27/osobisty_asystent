import { Copy, Download, Link2, Link2Off, Trash2, Upload } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";

import { Choice, ErrorText, Field, Group } from "../../components/Form";
import { dayKey } from "../../lib/format";
import { useT } from "../../lib/i18n";
import {
  shiftApi,
  useLeave,
  usePayRules,
  useShiftActions,
  type AllowanceInput,
  type CalendarInput,
  type PayRuleInput,
  type ShiftCalendar,
} from "../../lib/shifts";

export function Block({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <section className="glass space-y-3 p-5">
      <h2 className="card-title">{title}</h2>
      {note && <p className="text-[12.5px] text-text-dim">{note}</p>}
      {children}
    </section>
  );
}

export function CalendarProps({ calendar, onDeleted }: { calendar: ShiftCalendar; onDeleted: () => void }) {
  const t = useT();
  const actions = useShiftActions();
  const initial: CalendarInput = { name: calendar.name, owner: calendar.owner, color: calendar.color, timezone: calendar.timezone, holiday_region: calendar.holiday_region };
  const [draft, setDraft] = useState(initial);
  // Po zapisie grafik wraca z serwera jako nowy obiekt: formularz pokazuje zapisane wartości.
  useEffect(() => setDraft(initial), [calendar]);
  const dirty = JSON.stringify(draft) !== JSON.stringify(initial);

  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={t("sh.cal.name")}>
          <input className="input" value={draft.name} maxLength={80} onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
        </Field>
        <Group label={t("sh.cal.owner")}>
          <Choice
            value={draft.owner}
            onChange={(owner) => setDraft({ ...draft, owner })}
            options={[
              { id: "me", label: t("sh.cal.owner.me") },
              { id: "other", label: t("sh.cal.owner.other") },
            ]}
          />
        </Group>
        <Field label={t("sh.cal.color")}>
          <input className="input h-[38px] p-1" type="color" value={draft.color} onChange={(e) => setDraft({ ...draft, color: e.target.value })} />
        </Field>
        <Field label={t("settings.timezone")}>
          <input className="input" value={draft.timezone} onChange={(e) => setDraft({ ...draft, timezone: e.target.value })} />
        </Field>
        <Field label={t("sh.cal.holidays")}>
          <select className="input" value={draft.holiday_region} onChange={(e) => setDraft({ ...draft, holiday_region: e.target.value as CalendarInput["holiday_region"] })}>
            <option value="england-and-wales">{t("sh.cal.holidays.uk")}</option>
            <option value="poland">{t("sh.cal.holidays.pl")}</option>
            <option value="none">{t("sh.cal.holidays.none")}</option>
          </select>
        </Field>
      </div>
      <ErrorText>{actions.error}</ErrorText>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn-primary" disabled={!dirty || actions.pending} onClick={() => actions.run(() => shiftApi.patchCalendar(calendar.id, draft))}>
          {t("common.save")}
        </button>
        <button
          type="button"
          className="btn-ghost ml-auto text-hot"
          onClick={async () => {
            if (window.confirm(t("sh.cal.confirmDelete", { name: calendar.name })) && (await actions.run(() => shiftApi.deleteCalendar(calendar.id)))) onDeleted();
          }}
        >
          <Trash2 className="h-4 w-4" /> {t("sh.cal.delete")}
        </button>
      </div>
    </div>
  );
}

const PAY_DEFAULT = (today: string): PayRuleInput => ({
  valid_from: today,
  currency: "GBP",
  base_rate: 0,
  night_start: "22:00",
  night_end: "06:00",
  night_multiplier: 1,
  weekend_multiplier: 1,
  holiday_multiplier: 1,
  overtime_multiplier: 1,
});

export function PayRules({ calendar }: { calendar: ShiftCalendar }) {
  const t = useT();
  const rules = usePayRules(calendar.id);
  const actions = useShiftActions();
  const today = dayKey(new Date(), calendar.timezone);
  const latest = rules.data?.at(-1);
  const [draft, setDraft] = useState<PayRuleInput>(PAY_DEFAULT(today));
  useEffect(() => {
    if (latest) {
      const { id: _id, calendar_id: _c, ...rest } = latest;
      setDraft({ ...rest, valid_from: today });
    }
  }, [latest?.id]); // nowa stawka startuje od ostatniej, z dzisiejszą datą
  const num = (key: keyof PayRuleInput) => (e: React.ChangeEvent<HTMLInputElement>) => setDraft({ ...draft, [key]: Number(e.target.value) });

  return (
    <div className="space-y-4">
      {(rules.data ?? []).length > 0 && (
        <ul className="space-y-1.5">
          {rules.data!.map((r) => (
            <li key={r.id} className="flex flex-wrap items-center gap-x-3 rounded-lg border border-line px-3 py-2 text-[13px]">
              <span className="font-semibold">
                {r.base_rate.toFixed(2)} {r.currency}/h
              </span>
              <span className="text-text-dim">{t("sh.pay.from", { day: r.valid_from })}</span>
              <span className="text-text-mute">
                {t("sh.pay.multipliers", { night: r.night_multiplier, weekend: r.weekend_multiplier, holiday: r.holiday_multiplier, overtime: r.overtime_multiplier })}
              </span>
              <button type="button" className="icon-btn ml-auto" aria-label={t("sh.pay.delete")} onClick={() => actions.run(() => shiftApi.deletePayRule(r.id))}>
                <Trash2 className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Field label={t("sh.pay.validFrom")}>
          <input className="input" type="date" value={draft.valid_from} onChange={(e) => e.target.value && setDraft({ ...draft, valid_from: e.target.value })} />
        </Field>
        <Field label={t("sh.pay.rate")}>
          <input className="input" type="number" min={0} step="0.01" value={draft.base_rate} onChange={num("base_rate")} />
        </Field>
        <Field label={t("sh.pay.currency")}>
          <input className="input uppercase" maxLength={3} value={draft.currency} onChange={(e) => setDraft({ ...draft, currency: e.target.value.toUpperCase() })} />
        </Field>
        <div />
        <Field label={t("sh.pay.nightStart")}>
          <input className="input" type="time" value={draft.night_start} onChange={(e) => setDraft({ ...draft, night_start: e.target.value })} />
        </Field>
        <Field label={t("sh.pay.nightEnd")}>
          <input className="input" type="time" value={draft.night_end} onChange={(e) => setDraft({ ...draft, night_end: e.target.value })} />
        </Field>
        <Field label={t("sh.pay.night")}>
          <input className="input" type="number" min={0} max={10} step="0.05" value={draft.night_multiplier} onChange={num("night_multiplier")} />
        </Field>
        <Field label={t("sh.pay.weekend")}>
          <input className="input" type="number" min={0} max={10} step="0.05" value={draft.weekend_multiplier} onChange={num("weekend_multiplier")} />
        </Field>
        <Field label={t("sh.pay.holiday")}>
          <input className="input" type="number" min={0} max={10} step="0.05" value={draft.holiday_multiplier} onChange={num("holiday_multiplier")} />
        </Field>
        <Field label={t("sh.pay.overtime")}>
          <input className="input" type="number" min={0} max={10} step="0.05" value={draft.overtime_multiplier} onChange={num("overtime_multiplier")} />
        </Field>
      </div>
      <ErrorText>{actions.error}</ErrorText>
      <button type="button" className="btn-primary" disabled={actions.pending} onClick={() => actions.run(() => shiftApi.savePayRule(calendar.id, draft))}>
        {t("common.save")}
      </button>
    </div>
  );
}

export function LeaveAllowanceForm({ calendar }: { calendar: ShiftCalendar }) {
  const t = useT();
  const leave = useLeave(calendar.id);
  const actions = useShiftActions();
  const today = dayKey(new Date(), calendar.timezone);
  const latest = leave.data?.allowances.at(-1);
  const [draft, setDraft] = useState<AllowanceInput>({ year_start: `${today.slice(0, 4)}-01-01`, unit: "days", amount: 28, carried_over: 0, hours_per_day: 12 });
  useEffect(() => {
    if (latest) {
      const { id: _id, calendar_id: _c, ...rest } = latest;
      setDraft(rest);
    }
  }, [latest?.id]);

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <Field label={t("sh.leave.yearStart")}>
          <input className="input" type="date" value={draft.year_start} onChange={(e) => e.target.value && setDraft({ ...draft, year_start: e.target.value })} />
        </Field>
        <Group label={t("sh.leave.unit")}>
          <Choice
            value={draft.unit}
            onChange={(unit) => setDraft({ ...draft, unit })}
            options={[
              { id: "days", label: t("sh.leave.days") },
              { id: "hours", label: t("sh.leave.hours") },
            ]}
          />
        </Group>
        <Field label={t("sh.leave.amount")}>
          <input className="input" type="number" min={0} step="0.5" value={draft.amount} onChange={(e) => setDraft({ ...draft, amount: Number(e.target.value) })} />
        </Field>
        <Field label={t("sh.leave.carried")}>
          <input className="input" type="number" step="0.5" value={draft.carried_over} onChange={(e) => setDraft({ ...draft, carried_over: Number(e.target.value) })} />
        </Field>
        <Field label={t("sh.leave.hoursPerDay")} hint={t("sh.leave.hoursPerDayHint")}>
          <input className="input" type="number" min={1} max={24} step="0.5" value={draft.hours_per_day} onChange={(e) => setDraft({ ...draft, hours_per_day: Number(e.target.value) })} />
        </Field>
      </div>
      <ErrorText>{actions.error}</ErrorText>
      <button type="button" className="btn-primary" disabled={actions.pending} onClick={() => actions.run(() => shiftApi.saveAllowance(calendar.id, draft))}>
        {t("common.save")}
      </button>
    </div>
  );
}

export function ShareExport({ calendar }: { calendar: ShiftCalendar }) {
  const t = useT();
  const actions = useShiftActions();
  const [copied, setCopied] = useState(false);
  const url = calendar.share_token ? `${window.location.origin}/ics/${calendar.share_token}.ics` : null;

  return (
    <div className="space-y-3">
      <p className="text-[12.5px] text-text-dim">{t("sh.share.note")}</p>
      {url ? (
        <div className="space-y-2">
          <div className="flex gap-2">
            <input className="input font-mono text-[12px]" readOnly value={url} aria-label={t("sh.share.link")} onFocus={(e) => e.target.select()} />
            <button
              type="button"
              className="icon-btn h-[38px] w-[38px] shrink-0"
              aria-label={t("sh.share.copy")}
              onClick={async () => {
                await navigator.clipboard?.writeText(url).catch(() => undefined);
                setCopied(true);
              }}
            >
              <Copy className="h-4 w-4" />
            </button>
          </div>
          {copied && <p className="text-[12px] text-ok">{t("sh.share.copied")}</p>}
          {["127.0.0.1", "localhost"].includes(window.location.hostname) && <p className="text-[12px] text-warm">{t("sh.share.localNote")}</p>}
          <button type="button" className="btn-ghost" onClick={() => actions.run(() => shiftApi.share(calendar.id, false))}>
            <Link2Off className="h-4 w-4" /> {t("sh.share.disable")}
          </button>
        </div>
      ) : (
        <button type="button" className="btn-ghost" onClick={() => actions.run(() => shiftApi.share(calendar.id, true))}>
          <Link2 className="h-4 w-4" /> {t("sh.share.enable")}
        </button>
      )}
      <a className="btn-ghost w-fit" href={`/api/shifts/calendars/${calendar.id}/export.ics`} download>
        <Download className="h-4 w-4" /> {t("sh.share.download")}
      </a>
      <ErrorText>{actions.error}</ErrorText>
    </div>
  );
}

/** Eksport wszystkich grafików do pliku JSON i import z takiego pliku (dodaje grafiki; całość cofa jedno „Cofnij”). */
export function ExportImport() {
  const t = useT();
  const actions = useShiftActions();
  const [result, setResult] = useState<string | null>(null);

  async function importFile(file: File) {
    setResult(null);
    let data: unknown;
    try {
      data = JSON.parse(await file.text());
    } catch {
      actions.setError(t("sh.import.notJson"));
      return;
    }
    const counts = await actions.run(() => shiftApi.importJson(data));
    if (counts) setResult(t("sh.import.done", { calendars: counts.calendars, overrides: counts.overrides, notes: counts.notes }));
  }

  return (
    <div className="space-y-3">
      <p className="text-[12.5px] text-text-dim">{t("sh.import.note")}</p>
      <div className="flex flex-wrap gap-2">
        <a className="btn-ghost" href="/api/shifts/export.json" download>
          <Download className="h-4 w-4" /> {t("sh.import.export")}
        </a>
        <label className="btn-ghost cursor-pointer">
          <Upload className="h-4 w-4" /> {t("sh.import.import")}
          <input
            type="file"
            accept="application/json,.json"
            className="sr-only"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) void importFile(file);
            }}
          />
        </label>
      </div>
      {result && <p className="text-[12.5px] text-ok">{result}</p>}
      <ErrorText>{actions.error}</ErrorText>
    </div>
  );
}
