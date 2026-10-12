import { useT } from "../lib/i18n";

export function Logo() {
  const t = useT();
  return (
    <div className="flex items-center gap-3">
      <svg viewBox="0 0 64 64" className="h-11 w-11 drop-shadow-[0_0_12px_rgb(56_189_248/0.45)]" aria-hidden>
        <defs>
          <linearGradient id="logo" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#a5f3fc" />
            <stop offset="1" stopColor="#2563eb" />
          </linearGradient>
        </defs>
        <path d="M32 6 L58 56 H45 L32 30 L19 56 H6 Z" fill="url(#logo)" />
        <path d="M24 46 H40 L37 40 H27 Z" fill="#7dd3fc" opacity=".85" />
      </svg>
      <div className="hidden leading-tight md:block">
        <div className="font-display text-[22px] font-normal tracking-[0.12em]">AEGIS</div>
        <div className="text-[10.5px] tracking-[0.25em] text-text-dim uppercase">{t("brand.subtitle")}</div>
      </div>
    </div>
  );
}
