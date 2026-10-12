import { Undo2 } from "lucide-react";

import { ErrorText } from "../../components/Form";
import { Loading } from "../../components/States";
import { formatShortDate, formatTime } from "../../lib/format";
import { useLang, useT } from "../../lib/i18n";
import { shiftApi, useShiftActions, useShiftHistory } from "../../lib/shifts";

/** Każda zmiana w grafiku (także zrobiona przez asystenta) z możliwością cofnięcia. */
export function HistoryPanel({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const history = useShiftHistory();
  const actions = useShiftActions();
  if (!history.data) return <Loading />;
  return (
    <section className="glass space-y-3 p-5">
      <h2 className="card-title">{t("sh.history.title")}</h2>
      <ErrorText>{actions.error}</ErrorText>
      {history.data.length === 0 && <p className="text-[13px] text-text-dim">{t("settings.history.empty")}</p>}
      <ul className="divide-y divide-line/60" data-testid="shift-history">
        {history.data.map((entry) => (
          <li key={entry.group_id} className="flex items-center gap-3 py-2 text-[13px]">
            <span className="w-28 shrink-0 text-[12px] text-text-dim">
              {formatShortDate(entry.at, tz, lang)} {formatTime(entry.at, tz, lang)}
            </span>
            <span className={`flex-1 ${entry.undone ? "text-text-mute line-through" : ""}`}>{entry.summary}</span>
            {entry.source !== "user" && <span className="chip border-line text-text-dim">{t(entry.source === "undo" ? "sh.history.undo" : "sh.history.assistant")}</span>}
            {!entry.undone && entry.source !== "undo" && (
              <button type="button" className="btn-ghost px-2.5 py-1 text-[12px]" disabled={actions.pending} onClick={() => actions.run(() => shiftApi.undo(entry.group_id))}>
                <Undo2 className="h-3.5 w-3.5" /> {t("common.undo")}
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
