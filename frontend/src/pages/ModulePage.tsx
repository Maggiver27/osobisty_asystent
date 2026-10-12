import { Construction } from "lucide-react";

import { useT, type TranslationKey } from "../lib/i18n";

/** Zapowiedź modułu, który powstaje w późniejszym etapie planu (docs/plan-budowy.md). */
export function ModulePage({ title, stage, description }: { title: TranslationKey; stage: string; description: string }) {
  const t = useT();
  return (
    <div className="px-4 pb-24 md:px-6">
      <h1 className="mb-4 font-display text-[30px] font-light tracking-[0.12em] uppercase">{t(title)}</h1>
      <div className="glass flex max-w-3xl gap-4 p-6">
        <Construction className="h-6 w-6 shrink-0 text-warm" />
        <div>
          <p className="mb-2 font-medium">{t("common.moduleSoon", { stage })}</p>
          <p className="text-[14px] text-text-dim">{description}</p>
        </div>
      </div>
    </div>
  );
}
