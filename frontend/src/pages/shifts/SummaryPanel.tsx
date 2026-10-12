import { Download, Printer } from "lucide-react";
import { useState } from "react";

import { Choice, Field } from "../../components/Form";
import { Loading } from "../../components/States";
import { dayKey } from "../../lib/format";
import { addDays, addMonths, monthEnd, monthStart, weekdayIndex, type Day } from "../../lib/days";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import { useLeave, useStats, useSwaps, type ShiftCalendar } from "../../lib/shifts";
import { Block } from "./CalendarPanel";
import { minutesLabel } from "./common";
import { CommonOff } from "./YearListViews";

type Period = "week" | "month" | "previous" | "year" | "custom";

export function SummaryPanel({ calendar, calendars, tz }: { calendar: ShiftCalendar; calendars: ShiftCalendar[]; tz: string }) {
  const t = useT();
  const today = dayKey(new Date(), calendar.timezone);
  const [period, setPeriod] = useState<Period>("month");
  const [from, setFrom] = useState(monthStart(today));
  const [to, setTo] = useState(monthEnd(today));
  const monday = addDays(today, -weekdayIndex(today));
  const range: [Day, Day] =
    period === "week"
      ? [monday, addDays(monday, 6)]
      : period === "month"
      ? [monthStart(today), monthEnd(today)]
      : period === "previous"
        ? [addMonths(today, -1), monthEnd(addMonths(today, -1))]
        : period === "year"
          ? [`${today.slice(0, 4)}-01-01`, `${today.slice(0, 4)}-12-31`]
          : [from, to <= from ? from : to];

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[2fr_1fr]">
      <Block title={t("sh.stats.title")}>
        <div className="flex flex-wrap items-end gap-3">
          <Choice
            value={period}
            onChange={setPeriod}
            options={[
              { id: "week", label: t("sh.stats.week") },
              { id: "month", label: t("sh.stats.month") },
              { id: "previous", label: t("sh.stats.previous") },
              { id: "year", label: t("sh.stats.year") },
              { id: "custom", label: t("sh.stats.custom") },
            ]}
          />
          {period === "custom" && (
            <div className="flex gap-2">
              <Field label={t("sh.stats.from")}>
                <input className="input" type="date" value={from} onChange={(e) => e.target.value && setFrom(e.target.value)} />
              </Field>
              <Field label={t("sh.stats.to")}>
                <input className="input" type="date" value={to} onChange={(e) => e.target.value && setTo(e.target.value)} />
              </Field>
            </div>
          )}
        </div>
        <Stats calendar={calendar} from={range[0]} to={range[1]} />
      </Block>
      <div className="space-y-4">
        <Block title={t("sh.leave.title")}>
          <Leave calendar={calendar} />
        </Block>
        <Block title={t("sh.swaps.title")} note={t("sh.swaps.note")}>
          <Swaps calendar={calendar} />
        </Block>
        {calendars.length > 1 && (
          <Block title={t("sh.common.title")} note={t("sh.common.note", { names: calendars.map((c) => c.name).join(", ") })}>
            <CommonOff calendars={calendars} tz={tz} />
          </Block>
        )}
      </div>
    </div>
  );
}

function Stats({ calendar, from, to }: { calendar: ShiftCalendar; from: Day; to: Day }) {
  const t = useT();
  const lang = useLang();
  const stats = useStats(calendar.id, from, to);
  if (!stats.data) return <Loading />;
  const s = stats.data;
  const money = (value: number, currency: string) =>
    new Intl.NumberFormat(lang === "pl" ? "pl-PL" : "en-GB", { style: "currency", currency }).format(value);
  const tiles: [string, string][] = [
    [t("sh.stats.shifts"), String(s.shifts)],
    [t("sh.stats.worked"), minutesLabel(s.worked_minutes, lang)],
    [t("sh.stats.nights"), String(s.nights)],
    [t("sh.stats.weekends"), String(s.weekend_shifts)],
    [t("sh.stats.holidays"), String(s.holiday_shifts)],
    [t("sh.stats.overtime"), minutesLabel(s.overtime_minutes, lang)],
    [t("sh.stats.onCall"), minutesLabel(s.on_call_minutes, lang)],
    [t("sh.stats.leave"), String(s.leave_days)],
    [t("sh.stats.sick"), String(s.sick_days)],
  ];

  return (
    <div className="space-y-4" data-testid="stats">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {tiles.map(([label, value]) => (
          <div key={label} className="rounded-lg border border-line px-3 py-2">
            <div className="text-[11.5px] text-text-dim">{label}</div>
            <div className="text-[18px] font-semibold tabular-nums">{value}</div>
          </div>
        ))}
      </div>
      {s.pay ? (
        <div className="rounded-lg border border-ok/40 bg-ok/5 px-3 py-2.5">
          <div className="text-[11.5px] text-text-dim">{t("sh.stats.pay")}</div>
          <div className="text-[22px] font-semibold tabular-nums">{money(s.pay.gross, s.pay.currency)}</div>
          <div className="mt-1 flex flex-wrap gap-x-3 text-[12px] text-text-dim">
            {Object.entries(s.pay.minutes)
              .filter(([, minutes]) => minutes > 0)
              .map(([kind, minutes]) => (
                <span key={kind}>
                  {t(`sh.pay.part.${kind}` as TranslationKey)}: {minutesLabel(minutes, lang)}
                </span>
              ))}
          </div>
        </div>
      ) : (
        <p className="text-[12.5px] text-text-dim">{t("sh.stats.noPay")}</p>
      )}
      <div className="flex flex-wrap gap-2 print:hidden">
        <a className="btn-ghost w-fit" href={`/api/shifts/calendars/${calendar.id}/stats.csv?start=${from}&end=${to}`} download>
          <Download className="h-4 w-4" /> {t("sh.stats.csv")}
        </a>
        <button type="button" className="btn-ghost" onClick={() => window.print()}>
          <Printer className="h-4 w-4" /> {t("sh.print")}
        </button>
      </div>
    </div>
  );
}

function Leave({ calendar }: { calendar: ShiftCalendar }) {
  const t = useT();
  const leave = useLeave(calendar.id);
  const s = leave.data?.status;
  if (!leave.data) return <Loading />;
  if (!s) return <p className="text-[12.5px] text-text-dim">{t("sh.leave.none")}</p>;
  const unit = s.unit === "days" ? t("sh.leave.days") : t("sh.leave.hours");
  const total = s.entitlement + s.carried_over;
  const usedShare = total ? Math.min(100, (s.used / total) * 100) : 0;
  const plannedShare = total ? Math.min(100 - usedShare, (s.planned / total) * 100) : 0;
  return (
    <div className="space-y-2" data-testid="leave">
      <div className="text-[26px] font-semibold tabular-nums">
        {s.remaining} <span className="text-[13px] font-normal text-text-dim">{t("sh.leave.left", { unit })}</span>
      </div>
      <div className="flex h-2 overflow-hidden rounded-full bg-line">
        <span className="bg-glow" style={{ width: `${usedShare}%` }} />
        <span className="bg-violet" style={{ width: `${plannedShare}%` }} />
      </div>
      <p className="text-[12px] text-text-dim">
        {t("sh.leave.summary", { used: s.used, planned: s.planned, total, unit, from: s.year_start, to: s.year_end })}
      </p>
    </div>
  );
}

function Swaps({ calendar }: { calendar: ShiftCalendar }) {
  const t = useT();
  const swaps = useSwaps(calendar.id);
  if (!swaps.data) return <Loading />;
  if (!swaps.data.length) return <p className="text-[12.5px] text-text-dim">{t("sh.swaps.none")}</p>;
  return (
    <ul className="space-y-1.5">
      {swaps.data.map((entry) => (
        <li key={entry.person} className="flex items-center justify-between rounded-lg border border-line px-3 py-2 text-[13px]">
          <span>{entry.person}</span>
          <span className={entry.balance > 0 ? "text-ok" : entry.balance < 0 ? "text-warm" : "text-text-dim"}>
            {entry.balance > 0 ? t("sh.swaps.owesYou", { n: entry.balance }) : entry.balance < 0 ? t("sh.swaps.youOwe", { n: -entry.balance }) : t("sh.swaps.even")}
          </span>
        </li>
      ))}
    </ul>
  );
}
