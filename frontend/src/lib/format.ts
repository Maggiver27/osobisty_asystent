// Formatowanie dat i godzin zawsze w strefie z ustawień (np. Europe/London), niezależnie od urządzenia.

export type Lang = "pl" | "en";

const locale = (lang: Lang) => (lang === "pl" ? "pl-PL" : "en-GB");

export function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function formatTime(iso: string | Date, tz: string, lang: Lang): string {
  return new Intl.DateTimeFormat(locale(lang), { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: tz }).format(new Date(iso));
}

export function formatLongDate(date: Date, tz: string, lang: Lang): string {
  const text = new Intl.DateTimeFormat(locale(lang), { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: tz }).format(date);
  return capitalize(text);
}

export function formatShortDate(iso: string | Date, tz: string, lang: Lang): string {
  return new Intl.DateTimeFormat(locale(lang), { weekday: "short", day: "numeric", month: "short", timeZone: tz }).format(new Date(iso));
}

/** Klucz dnia (RRRR-MM-DD) w danej strefie. */
export function dayKey(iso: string | Date, tz: string): string {
  const parts = new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", timeZone: tz }).formatToParts(new Date(iso));
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "";
  return `${get("year")}-${get("month")}-${get("day")}`;
}

/** Różnica w dniach kalendarzowych między dniem `iso` a `now` w strefie tz (0 = dziś, 1 = jutro, -1 = wczoraj). */
export function dayOffset(iso: string | Date, now: Date, tz: string): number {
  const a = Date.parse(dayKey(iso, tz));
  const b = Date.parse(dayKey(now, tz));
  return Math.round((a - b) / 86_400_000);
}

/** „Dziś, 11:00” / „Jutro” / „Wczoraj” / „pt, 16 paź”. */
export function relativeDay(iso: string, now: Date, tz: string, lang: Lang, withTime = false): string {
  const offset = dayOffset(iso, now, tz);
  const words = lang === "pl" ? { 0: "Dziś", 1: "Jutro", [-1]: "Wczoraj" } : { 0: "Today", 1: "Tomorrow", [-1]: "Yesterday" };
  const day = offset in words ? words[offset as 0 | 1 | -1] : formatShortDate(iso, tz, lang);
  return withTime ? `${day}, ${formatTime(iso, tz, lang)}` : day;
}

/** „za 1 h 18 min” / „in 1h 18m”; null, jeśli już trwa albo minęło. */
export function countdown(iso: string, now: Date, lang: Lang): string | null {
  const minutes = Math.round((new Date(iso).getTime() - now.getTime()) / 60_000);
  if (minutes <= 0) return null;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (lang === "pl") return `za ${h ? `${h} h ` : ""}${m} min`.replace(" 0 min", "");
  return `in ${h ? `${h}h ` : ""}${m}m`.replace(" 0m", "");
}

export function durationLabel(startIso: string, endIso: string, lang: Lang): string {
  const minutes = Math.round((new Date(endIso).getTime() - new Date(startIso).getTime()) / 60_000);
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (lang === "pl") return [h ? `${h} h` : "", m ? `${m} min` : ""].filter(Boolean).join(" ");
  return [h ? `${h}h` : "", m ? `${m}m` : ""].filter(Boolean).join(" ");
}
