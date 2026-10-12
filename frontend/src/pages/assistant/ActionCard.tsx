import { Check, X } from "lucide-react";

import { ErrorText } from "../../components/Form";
import { aiApi, useAiRun, type ActionStatus, type AiAction } from "../../lib/ai";
import { relativeDay } from "../../lib/format";
import { useLang, useT } from "../../lib/i18n";
import { useNow } from "../../lib/useNow";

export const STATUS_COLOR: Record<ActionStatus, string> = {
  pending: "text-warm",
  executed: "text-ok",
  rejected: "text-text-mute",
  failed: "text-hot",
  expired: "text-text-mute",
};

/** Propozycja asystenta: dokładnie ta treść (skrót) idzie do zatwierdzenia. */
export function ActionCard({ action, tz, showReason = false }: { action: AiAction; tz: string; showReason?: boolean }) {
  const t = useT();
  const lang = useLang();
  const now = useNow(60_000);
  const { run, pending, error } = useAiRun();
  return (
    <div className="mt-2 rounded-xl border border-line bg-ink-850/60 p-3 text-left" data-testid="ai-action">
      <div className="mb-1 flex items-center gap-2 text-[11.5px]">
        <span className="chip border-line text-text-dim">{t(`ai.cat.${action.category}`)}</span>
        <span className={`ml-auto font-medium ${STATUS_COLOR[action.status]}`} data-testid="ai-action-status">
          {t(`ai.status.${action.status}`)}
        </span>
      </div>
      <p className="text-[13.5px] whitespace-pre-line">{action.preview}</p>
      {showReason && action.reason && <p className="mt-1 truncate text-[11.5px] text-text-dim">{t("ai.because", { text: action.reason })}</p>}
      {action.status === "failed" && <p className="mt-1 text-[12px] text-hot">{String(action.result?.error ?? "")}</p>}
      {action.status === "pending" && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <button type="button" className="btn-primary px-3 py-1 text-[12.5px]" disabled={pending} onClick={() => run(() => aiApi.approve(action))}>
            <Check className="h-3.5 w-3.5" /> {t("ai.approve")}
          </button>
          <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" disabled={pending} onClick={() => run(() => aiApi.reject(action.id))}>
            <X className="h-3.5 w-3.5" /> {t("ai.reject")}
          </button>
          <span className="ml-auto text-[11px] text-text-mute">{t("ai.expiresIn", { time: relativeDay(action.expires_at, now, tz, lang, true) })}</span>
        </div>
      )}
      <ErrorText>{error}</ErrorText>
    </div>
  );
}
