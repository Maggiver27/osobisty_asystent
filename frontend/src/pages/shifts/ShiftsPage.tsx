import { CalendarPlus } from "lucide-react";
import { useEffect, useState } from "react";

import { ErrorBox, Loading } from "../../components/States";
import { monthStart } from "../../lib/days";
import { dayKey } from "../../lib/format";
import { useT, type TranslationKey } from "../../lib/i18n";
import { useCalendars } from "../../lib/shifts";
import { Block, CalendarProps, ExportImport, LeaveAllowanceForm, PayRules, ShareExport } from "./CalendarPanel";
import { HistoryPanel } from "./HistoryPanel";
import { MonthView } from "./MonthView";
import { PatternPanel } from "./PatternPanel";
import { SummaryPanel } from "./SummaryPanel";
import { TypesEditor } from "./TypeForm";
import { Wizard } from "./Wizard";
import { ListView, YearView } from "./YearListViews";

type Tab = "month" | "year" | "list" | "summary" | "setup" | "history";
const TABS: { id: Tab; label: TranslationKey }[] = [
  { id: "month", label: "sh.tab.month" },
  { id: "year", label: "sh.tab.year" },
  { id: "list", label: "sh.tab.list" },
  { id: "summary", label: "sh.tab.summary" },
  { id: "setup", label: "sh.tab.setup" },
  { id: "history", label: "sh.tab.history" },
];

const ACTIVE_KEY = "asystent.grafik.aktywny";

function rememberedActive(): number | null {
  try {
    const value = Number(localStorage.getItem(ACTIVE_KEY));
    return Number.isFinite(value) && value > 0 ? value : null;
  } catch {
    return null;
  }
}

export function ShiftsPage({ tz }: { tz: string }) {
  const t = useT();
  const calendars = useCalendars();
  const [tab, setTab] = useState<Tab>("month");
  const [activeId, setActiveId] = useState<number | null>(rememberedActive);
  const [creating, setCreating] = useState(false);
  const [month, setMonth] = useState(monthStart(dayKey(new Date(), tz)));

  useEffect(() => {
    try {
      if (activeId) localStorage.setItem(ACTIVE_KEY, String(activeId));
    } catch {
      // brak dostępu do pamięci przeglądarki: wybór zostaje tylko do odświeżenia strony
    }
  }, [activeId]);

  if (calendars.isPending) return <Loading />;
  if (calendars.isError) return <ErrorBox onRetry={() => calendars.refetch()} />;
  const list = calendars.data;
  const active = list.find((c) => c.id === activeId) ?? list.find((c) => c.owner === "me") ?? list[0];

  if (list.length === 0 || creating) {
    return (
      <div className="px-4 pb-24 md:px-6">
        <h1 className="mb-4 font-display text-[30px] font-light tracking-[0.12em] uppercase">{creating ? t("sh.wizard.titleNew") : t("sh.wizard.title")}</h1>
        <Wizard
          tz={tz}
          first={list.length === 0}
          onCancel={list.length ? () => setCreating(false) : undefined}
          onDone={(created) => {
            setActiveId(created.id);
            setCreating(false);
            setTab("month");
          }}
        />
      </div>
    );
  }

  return (
    <div className="space-y-4 px-4 pb-24 md:px-6">
      <div className="flex flex-wrap items-center gap-3 print:hidden">
        <h1 className="font-display text-[30px] font-light tracking-[0.12em] uppercase">{t("nav.shifts")}</h1>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label={t("sh.calendars")}>
          {list.map((c) => (
            <button
              key={c.id}
              type="button"
              aria-pressed={c.id === active.id}
              onClick={() => setActiveId(c.id)}
              className={`flex items-center gap-2 rounded-full border px-3 py-1 text-[13px] transition ${c.id === active.id ? "border-glow bg-accent/15" : "border-line text-text-dim hover:border-line-strong"}`}
            >
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: c.color }} /> {c.name}
            </button>
          ))}
        </div>
        <button type="button" className="btn-ghost ml-auto px-3 py-1.5 text-[12.5px]" onClick={() => setCreating(true)}>
          <CalendarPlus className="h-4 w-4" /> {t("sh.newCalendar")}
        </button>
      </div>

      <div className="flex flex-wrap gap-1 print:hidden" role="tablist">
        {TABS.map(({ id, label }) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} className={`tab ${tab === id ? "tab-active" : ""}`} onClick={() => setTab(id)}>
            {t(label)}
          </button>
        ))}
      </div>

      {tab === "month" && <MonthView calendars={list} active={active} tz={tz} month={month} setMonth={setMonth} />}
      {tab === "year" && (
        <YearView
          active={active}
          tz={tz}
          month={month}
          setMonth={setMonth}
          onOpenMonth={(m) => {
            setMonth(m);
            setTab("month");
          }}
        />
      )}
      {tab === "list" && <ListView calendars={list} tz={tz} month={month} setMonth={setMonth} />}
      {tab === "summary" && <SummaryPanel key={active.id} calendar={active} calendars={list} tz={tz} />}
      {tab === "setup" && (
        <div key={active.id} className="grid items-start gap-4 xl:grid-cols-2">
          <div className="space-y-4">
            <Block title={t("sh.setup.types")} note={t("sh.setup.typesNote")}>
              <TypesEditor calendar={active} />
            </Block>
            <Block title={t("sh.setup.pattern")} note={t("sh.setup.patternNote")}>
              <PatternPanel calendar={active} />
            </Block>
          </div>
          <div className="space-y-4">
            <Block title={t("sh.setup.calendar")}>
              <CalendarProps calendar={active} onDeleted={() => setActiveId(null)} />
            </Block>
            <Block title={t("sh.setup.pay")} note={t("sh.setup.payNote")}>
              <PayRules calendar={active} />
            </Block>
            <Block title={t("sh.setup.leave")}>
              <LeaveAllowanceForm calendar={active} />
            </Block>
            <Block title={t("sh.setup.share")}>
              <ShareExport calendar={active} />
            </Block>
            <Block title={t("sh.setup.export")}>
              <ExportImport />
            </Block>
          </div>
        </div>
      )}
      {tab === "history" && <HistoryPanel tz={tz} />}
    </div>
  );
}
