import { Mic } from "lucide-react";
import { useState } from "react";

import { useLang } from "../lib/i18n";

/** Mikrofon z mockupu. Rozpoznawanie mowy powstaje w etapie 8. */
export function MicButton() {
  const lang = useLang();
  const [hint, setHint] = useState(false);
  return (
    <div className="fixed right-5 bottom-20 z-20 flex items-center gap-3 md:bottom-6 print:hidden">
      {hint && (
        <span className="glass px-3 py-2 text-[12px] text-text-dim">{lang === "pl" ? "Sterowanie głosem: etap 8 planu." : "Voice control: stage 8 of the plan."}</span>
      )}
      <button
        type="button"
        onClick={() => setHint((v) => !v)}
        aria-label="mikrofon"
        className="flex h-12 w-12 items-center md:h-16 md:w-16 justify-center rounded-full border-2 border-glow/80 bg-ink-850/80 text-glow shadow-[0_0_28px_rgb(56_189_248/0.55)] backdrop-blur transition hover:scale-105"
      >
        <Mic className="h-6 w-6 md:h-7 md:w-7" strokeWidth={1.8} />
      </button>
    </div>
  );
}
