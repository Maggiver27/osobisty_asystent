import { addDays, addMonths, diffDays, monthGrid, monthStart, weekdayIndex, type Day } from "../../lib/days";
import { zoned, type Occurrence } from "../../lib/calendar";

export type ViewKind = "day" | "3days" | "week" | "workweek" | "month" | "year" | "agenda";
export const VIEWS: ViewKind[] = ["day", "3days", "week", "workweek", "month", "year", "agenda"];

/** Początek tygodnia: poniedziałek albo niedziela (z ustawień). */
export function weekStart(day: Day, startsOn: "monday" | "sunday"): Day {
  const offset = startsOn === "monday" ? weekdayIndex(day) : (weekdayIndex(day) + 1) % 7;
  return addDays(day, -offset);
}

/** Widok „N dni” (id „3days” zostaje dla zgodności z zapisanymi ustawieniami): 2–14 dni od wybranego. */
export function clampDays(count: number): number {
  return Math.max(2, Math.min(14, Math.round(count) || 3));
}

/** Dni widoczne w widoku (dla siatki godzinowej) albo zakres do pobrania (miesiąc, rok, agenda). */
export function visibleDays(view: ViewKind, anchor: Day, startsOn: "monday" | "sunday", count = 3): Day[] {
  switch (view) {
    case "day":
      return [anchor];
    case "3days":
      return Array.from({ length: clampDays(count) }, (_, i) => addDays(anchor, i));
    case "week":
      return Array.from({ length: 7 }, (_, i) => addDays(weekStart(anchor, startsOn), i));
    case "workweek":
      return Array.from({ length: 5 }, (_, i) => addDays(weekStart(anchor, "monday"), i));
    case "month": {
      const grid = monthGrid(anchor);
      return startsOn === "monday" ? grid : grid.map((d) => addDays(d, -1));
    }
    case "year":
      return [`${anchor.slice(0, 4)}-01-01`, `${anchor.slice(0, 4)}-12-31`];
    case "agenda":
      return Array.from({ length: 30 }, (_, i) => addDays(anchor, i));
  }
}

/** Zakres zapytania [od, do) jako daty. */
export function viewRange(view: ViewKind, anchor: Day, startsOn: "monday" | "sunday", count = 3): [Day, Day] {
  const days = visibleDays(view, anchor, startsOn, count);
  if (view === "year") return [days[0], addDays(days[1], 1)];
  return [days[0], addDays(days[days.length - 1], 1)];
}

/** Przesunięcie widoku strzałkami. */
export function step(view: ViewKind, anchor: Day, direction: 1 | -1, count = 3): Day {
  switch (view) {
    case "day":
      return addDays(anchor, direction);
    case "3days":
      return addDays(anchor, clampDays(count) * direction);
    case "week":
    case "workweek":
      return addDays(anchor, 7 * direction);
    case "month":
      return addMonths(anchor, direction);
    case "year":
      return addMonths(monthStart(anchor), 12 * direction);
    case "agenda":
      return addDays(anchor, 30 * direction);
  }
}

export type Segment = { occ: Occurrence; start: number; end: number; col: number; cols: number; continuesBefore: boolean; continuesAfter: boolean };

/** Fragment wydarzenia w danym dniu (minuty od północy w strefie widoku). */
export function segmentFor(occ: Occurrence, day: Day, tz: string): { start: number; end: number; before: boolean; after: boolean } | null {
  if (occ.all_day) return null;
  const s = zoned(occ.start, tz);
  const e = zoned(occ.end, tz);
  if (e.day < day || s.day > day || (e.day === day && e.minutes === 0 && s.day < day)) return null;
  const start = s.day < day ? 0 : s.minutes;
  const end = e.day > day ? 1440 : e.minutes;
  if (end <= start && !(s.day === day && e.day === day && end === start)) return null;
  return { start, end: Math.max(end, start + 15), before: s.day < day, after: e.day > day };
}

/** Układ nachodzących wydarzeń w kolumny (jak w Google Calendar): grupy nakładających się, zachłannie po kolumnach. */
export function layoutDay(items: { occ: Occurrence; start: number; end: number; before: boolean; after: boolean }[]): Segment[] {
  const sorted = [...items].sort((a, b) => a.start - b.start || b.end - a.end);
  const result: Segment[] = [];
  let cluster: Segment[] = [];
  let clusterEnd = -1;
  const flush = () => {
    const cols = Math.max(1, ...cluster.map((s) => s.col + 1));
    for (const s of cluster) s.cols = cols;
    result.push(...cluster);
    cluster = [];
  };
  for (const item of sorted) {
    if (item.start >= clusterEnd && cluster.length) flush();
    const taken = new Set(cluster.filter((s) => s.end > item.start).map((s) => s.col));
    let col = 0;
    while (taken.has(col)) col += 1;
    cluster.push({ occ: item.occ, start: item.start, end: item.end, col, cols: 1, continuesBefore: item.before, continuesAfter: item.after });
    clusterEnd = Math.max(clusterEnd, item.end);
  }
  if (cluster.length) flush();
  return result;
}

/** Czy całodniowe wydarzenie obejmuje dzień (koniec „wyłączny”, jak w iCalendar). */
export function coversDay(occ: Occurrence, day: Day): boolean {
  return occ.all_day && occ.start.slice(0, 10) <= day && occ.end.slice(0, 10) > day;
}

export function snap(minutes: number, stepMinutes = 15): number {
  return Math.max(0, Math.min(1440, Math.round(minutes / stepMinutes) * stepMinutes));
}

export function daysBetween(a: Day, b: Day): number {
  return diffDays(b, a);
}

export function isoWeek(day: Day): number {
  const date = new Date(`${day}T12:00:00Z`);
  const thursday = new Date(date);
  thursday.setUTCDate(date.getUTCDate() + 3 - ((date.getUTCDay() + 6) % 7));
  const firstThursday = new Date(Date.UTC(thursday.getUTCFullYear(), 0, 4));
  return 1 + Math.round(((thursday.getTime() - firstThursday.getTime()) / 86_400_000 - 3 + ((firstThursday.getUTCDay() + 6) % 7)) / 7);
}
