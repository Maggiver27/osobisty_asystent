import { formatTime, type Lang } from "../../lib/format";
import type { Translate, TranslationKey } from "../../lib/i18n";
import type { Kind, ShiftInstance, ShiftType } from "../../lib/shifts";

export function hours(shift: Pick<ShiftInstance, "start" | "end">, tz: string, lang: Lang): string {
  if (!shift.start || !shift.end) return "";
  return `${formatTime(shift.start, tz, lang)}–${formatTime(shift.end, tz, lang)}`;
}

/** „06–18” do ciasnych komórek; pełne minuty tylko, gdy nie są okrągłe. */
export function shortHours(shift: Pick<ShiftInstance, "start" | "end">, tz: string, lang: Lang): string {
  if (!shift.start || !shift.end) return "";
  const cut = (iso: string) => formatTime(iso, tz, lang).replace(/:00$/, "");
  return `${cut(shift.start)}–${cut(shift.end)}`;
}

export function minutesLabel(minutes: number, lang: Lang): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (lang === "pl") return [h ? `${h} h` : "", m ? `${m} min` : ""].filter(Boolean).join(" ") || "0 h";
  return [h ? `${h}h` : "", m ? `${m}m` : ""].filter(Boolean).join(" ") || "0h";
}

export function kindLabel(kind: Kind, t: Translate): string {
  return t(`sh.kind.${kind}` as TranslationKey);
}

export function typeHours(type: Pick<ShiftType, "start" | "end">): string {
  return type.start && type.end ? `${type.start}–${type.end}` : "";
}

/** Czytelny kolor tekstu na tle w kolorze zmiany. */
export function readableOn(color: string): string {
  const hex = color.replace("#", "");
  if (!/^[0-9a-f]{6}$/i.test(hex)) return "#fff";
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return luminance > 0.6 ? "#081226" : "#fff";
}

export function CodeBadge({ code, color, size = "md" }: { code: string; color: string; size?: "sm" | "md" }) {
  const box = size === "sm" ? "h-5 min-w-5 text-[11px]" : "h-7 min-w-7 text-[13px]";
  return (
    <span className={`inline-flex items-center justify-center rounded-md px-1 font-bold ${box}`} style={{ background: color, color: readableOn(color) }}>
      {code}
    </span>
  );
}
