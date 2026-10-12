// Dni jako tekst RRRR-MM-DD (bez godzin i stref), liczone w UTC, żeby zmiana czasu niczego nie przesuwała.

export type Day = string;

function parse(day: Day): Date {
  const [y, m, d] = day.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d));
}

function format(date: Date): Day {
  return date.toISOString().slice(0, 10);
}

export function addDays(day: Day, n: number): Day {
  const date = parse(day);
  date.setUTCDate(date.getUTCDate() + n);
  return format(date);
}

export function diffDays(a: Day, b: Day): number {
  return Math.round((parse(a).getTime() - parse(b).getTime()) / 86_400_000);
}

/** Dzień tygodnia: 0 = poniedziałek … 6 = niedziela. */
export function weekdayIndex(day: Day): number {
  return (parse(day).getUTCDay() + 6) % 7;
}

export function monthStart(day: Day): Day {
  return `${day.slice(0, 7)}-01`;
}

export function addMonths(day: Day, n: number): Day {
  const date = parse(monthStart(day));
  date.setUTCMonth(date.getUTCMonth() + n);
  return format(date);
}

export function monthEnd(day: Day): Day {
  return addDays(addMonths(day, 1), -1);
}

/** 6 tygodni od poniedziałku: siatka widoku miesiąca. */
export function monthGrid(day: Day): Day[] {
  const first = monthStart(day);
  const start = addDays(first, -weekdayIndex(first));
  return Array.from({ length: 42 }, (_, i) => addDays(start, i));
}

export function sameMonth(a: Day, b: Day): boolean {
  return a.slice(0, 7) === b.slice(0, 7);
}

/** Dzień jako Date w południe UTC: bezpieczny do formatowania nazw dni i miesięcy w każdej strefie. */
export function noon(day: Day): Date {
  return new Date(`${day}T12:00:00Z`);
}

export function dayLabel(day: Day, lang: "pl" | "en", options: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat(lang === "pl" ? "pl-PL" : "en-GB", { ...options, timeZone: "UTC" }).format(noon(day));
}

/** Ciągłe zakresy z listy dni (do wysłania wyjątków hurtem). */
export function ranges(days: Iterable<Day>): [Day, Day][] {
  const sorted = [...new Set(days)].sort();
  const result: [Day, Day][] = [];
  for (const day of sorted) {
    const last = result.at(-1);
    if (last && addDays(last[1], 1) === day) last[1] = day;
    else result.push([day, day]);
  }
  return result;
}
