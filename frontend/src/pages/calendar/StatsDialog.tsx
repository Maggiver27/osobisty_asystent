import { Download, Printer } from "lucide-react";

import { Modal } from "../../components/Modal";
import { ErrorBox, Loading } from "../../components/States";
import { csvUrl, useStats, type StatsSlice } from "../../lib/calendar";
import { addDays, dayLabel, diffDays, type Day } from "../../lib/days";
import { useLang, useT } from "../../lib/i18n";

const MONDAY = "2026-10-12";

export function hoursLabel(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

function Bars({ items, total }: { items: { key: string; label: string; color: string; minutes: number }[]; total: number }) {
  return (
    <ul className="space-y-1.5">
      {items.map((item) => (
        <li key={item.key} className="text-[12.5px]">
          <div className="flex justify-between gap-2">
            <span className="truncate">{item.label}</span>
            <span className="shrink-0 text-text-dim tabular-nums">{hoursLabel(item.minutes)}</span>
          </div>
          <div className="mt-0.5 h-1.5 rounded-full bg-white/5">
            <div className="h-full rounded-full" style={{ width: `${total ? Math.max(2, (item.minutes / total) * 100) : 0}%`, background: item.color }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

/** Statystyki czasu dla zakresu widoku, z porównaniem do poprzedniego okresu tej samej długości. */
export function StatsDialog({ from, to, onClose }: { from: Day; to: Day; onClose: () => void }) {
  const t = useT();
  const lang = useLang();
  const length = diffDays(to, from);
  const current = useStats(from, to);
  const previous = useStats(addDays(from, -length), from);
  const stats = current.data;
  const slices = (list: StatsSlice[], fallback: string) =>
    list.map((s) => ({ key: String(s.id), label: s.name ?? fallback, color: s.color ?? "#64748b", minutes: s.minutes }));
  const weekdayMax = Math.max(1, ...(stats?.by_weekday ?? [0]));

  return (
    <Modal title={t("cal.stats")} onClose={onClose} wide>
      <div className="space-y-4" data-testid="stats-dialog">
        <p className="text-[12.5px] text-text-dim">
          {t("cal.stats.range", {
            from: dayLabel(from, lang, { day: "numeric", month: "short", year: "numeric" }),
            to: dayLabel(addDays(to, -1), lang, { day: "numeric", month: "short", year: "numeric" }),
          })}
        </p>
        {current.isPending && <Loading />}
        {current.isError && <ErrorBox onRetry={() => current.refetch()} />}
        {stats && (
          <>
            <div className="flex flex-wrap items-baseline gap-3">
              <span className="text-[13px] text-text-dim">{t("cal.stats.total")}</span>
              <span className="font-display text-[28px] font-light tabular-nums" data-testid="stats-total">
                {hoursLabel(stats.total_minutes)}
              </span>
              {previous.data && <span className="text-[12px] text-text-mute">{t("cal.stats.previous", { value: hoursLabel(previous.data.total_minutes) })}</span>}
            </div>
            {stats.total_minutes === 0 ? (
              <p className="text-[13px] text-text-dim">{t("cal.stats.empty")}</p>
            ) : (
              <div className="grid gap-5 sm:grid-cols-3">
                <section>
                  <h3 className="card-title mb-2">{t("cal.stats.byCategory")}</h3>
                  <Bars items={slices(stats.by_category, t("cal.noCategory"))} total={stats.total_minutes} />
                </section>
                <section>
                  <h3 className="card-title mb-2">{t("cal.stats.byCalendar")}</h3>
                  <Bars items={slices(stats.by_calendar, "")} total={stats.total_minutes} />
                </section>
                <section>
                  <h3 className="card-title mb-2">{t("cal.stats.byWeekday")}</h3>
                  <div className="flex h-28 items-end gap-1.5">
                    {stats.by_weekday.map((minutes, i) => (
                      <div key={i} className="flex flex-1 flex-col items-center gap-1" title={hoursLabel(minutes)}>
                        <div className="w-full rounded-t bg-accent/70" style={{ height: `${(minutes / weekdayMax) * 88}px` }} />
                        <span className="text-[10.5px] text-text-mute uppercase">{dayLabel(addDays(MONDAY, i), lang, { weekday: "narrow" })}</span>
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            )}
          </>
        )}
        <p className="text-[11.5px] text-text-mute">{t("cal.stats.note")}</p>
        <div className="flex flex-wrap gap-2 border-t border-line pt-4">
          <a className="btn-ghost px-3 py-1.5 text-[12.5px]" href={csvUrl(from, to)} download>
            <Download className="h-4 w-4" /> {t("cal.exportCsv")}
          </a>
          <button
            type="button"
            className="btn-ghost px-3 py-1.5 text-[12.5px]"
            onClick={() => {
              onClose();
              setTimeout(() => window.print(), 100);
            }}
          >
            <Printer className="h-4 w-4" /> {t("cal.print")}
          </button>
        </div>
      </div>
    </Modal>
  );
}
