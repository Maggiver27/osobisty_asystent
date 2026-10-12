import { Mic } from "lucide-react";
import { useLocation, useNavigate } from "react-router";

import { useT } from "../lib/i18n";

/** Okrągły przycisk z mockupu: otwiera rozmowę z asystentem (rozpoznawanie mowy dojdzie w etapie 8). */
export function MicButton() {
  const t = useT();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  if (pathname.startsWith("/asystent")) return null;
  return (
    <div className="fixed right-5 bottom-20 z-20 md:bottom-6 print:hidden">
      <button
        type="button"
        onClick={() => navigate("/asystent")}
        aria-label={t("ai.mic")}
        title={t("ai.mic")}
        className="flex h-12 w-12 items-center justify-center rounded-full border-2 border-glow/80 bg-ink-850/80 text-glow shadow-[0_0_28px_rgb(56_189_248/0.55)] backdrop-blur transition hover:scale-105 md:h-16 md:w-16"
      >
        <Mic className="h-6 w-6 md:h-7 md:w-7" strokeWidth={1.8} />
      </button>
    </div>
  );
}
