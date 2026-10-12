import { LoaderCircle, TriangleAlert } from "lucide-react";

import { useT } from "../lib/i18n";

export function Loading() {
  const t = useT();
  return (
    <div className="flex items-center justify-center gap-2 p-10 text-text-dim">
      <LoaderCircle className="h-5 w-5 animate-spin" /> {t("common.loading")}
    </div>
  );
}

export function ErrorBox({ onRetry }: { onRetry?: () => void }) {
  const t = useT();
  return (
    <div className="glass mx-4 flex items-center gap-3 p-5 md:mx-6">
      <TriangleAlert className="h-5 w-5 text-warm" />
      <span className="flex-1">{t("common.error")}</span>
      {onRetry && (
        <button type="button" className="btn-ghost" onClick={onRetry}>
          {t("common.retry")}
        </button>
      )}
    </div>
  );
}
