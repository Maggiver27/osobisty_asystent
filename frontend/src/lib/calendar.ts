// Kalendarz (etap 2): typy odpowiedzi /api/calendar, zapytania, zapisy i obliczenia czasu w strefie użytkownika.

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "./api";
import type { Day } from "./days";

export type CalendarRow = {
  id: number;
  name: string;
  color: string;
  kind: "local" | "subscription";
  visible: boolean;
  sort_order: number;
  timezone: string;
  default_reminders: number[];
  description: string;
  group_name: string;
  share_token: string | null;
  share_mode: "details" | "busy";
  caldav: boolean;
  source_url: string | null;
  refresh_minutes: number;
  last_refresh: string | null;
  last_error: string | null;
};

export type Busy = "busy" | "free" | "oof";
export type Privacy = "default" | "public" | "private";
export type Scope = "this" | "following" | "all";

export type Occurrence = {
  id: number;
  master_id: number;
  uid: string;
  calendar_id: number;
  recurrence_id: string;
  recurring: boolean;
  summary: string;
  location: string;
  description: string;
  url: string;
  start: string;
  end: string;
  all_day: boolean;
  tz: string;
  color: string;
  category_id: number | null;
  status: "confirmed" | "tentative" | "cancelled";
  busy: Busy;
  privacy: Privacy;
  reminders: { minutes: number }[];
  countdown: boolean;
  attendees: number;
  links: { title: string; url: string }[];
  buffer_before: number;
  buffer_after: number;
  travel_minutes: number;
  outdoor: boolean;
};

export type ShiftBlock = {
  calendar_id: number;
  date: Day;
  code: string;
  name: string;
  kind: string;
  color: string;
  start: string | null;
  end: string | null;
  mine: boolean;
};

export type Conflict = { type: "event" | "shift" | "sleep" | "leave"; title: string; start: string; end: string };

export type CalendarTask = {
  id: number;
  title: string;
  due: string;
  priority: number;
  all_day: boolean;
  project_id: number | null;
  estimate_minutes: number | null;
  block_event_id: number | null;
};

export type ViewData = {
  start: string;
  end: string;
  events: Occurrence[];
  tasks: CalendarTask[];
  shifts: ShiftBlock[];
  sleep: { start: string; end: string; after: string; calendar_id: number }[];
  holidays: { date: Day; name_pl: string; name_en: string; region: string }[];
  conflicts: Record<string, Conflict[]>;
};

export type Attendee = { name: string; email: string; status: string; optional: boolean; organizer: boolean };

// „before” i „first” są tylko dla zadań (dzień przed blokiem zmian, pierwszy dzień bloku).
export type ShiftRule = { calendar_id: number; on: "off" | "codes" | "after" | "before" | "first"; codes: string[]; until?: string | null };

export type EventInput = {
  calendar_id: number;
  summary: string;
  description: string;
  location: string;
  url: string;
  category_id: number | null;
  color: string | null;
  status: "confirmed" | "tentative" | "cancelled";
  busy: Busy;
  privacy: Privacy;
  all_day: boolean;
  start: string;
  end: string;
  tz: string;
  end_tz: string;
  rrule: string | null;
  shift_rule: ShiftRule | null;
  reminders: { minutes: number }[];
  attendees: Attendee[];
  links: { title: string; url: string }[];
  countdown: boolean;
  buffer_before: number;
  buffer_after: number;
  travel_minutes: number;
  outdoor: boolean;
};

export type EventDetail = EventInput & {
  id: number;
  uid: string;
  parent_id: number | null;
  recurrence_id: string;
  rdates: string[];
  exdates: string[];
  recurring: boolean;
  overrides: string[];
  sequence: number;
};

export type Category = { id: number; name: string; color: string; icon: string };
export type Template = { id: number; name: string; data: Partial<EventInput> & { duration_minutes?: number } };
export type HistoryEntry = { group_id: string; summary: string; source: string; at: string; undone: boolean; changes: number };
export type QuickPreview = { event: Partial<EventInput>; recognized: { type: string; text: string }[]; tags: string[]; problems: string[] };
export type SearchHit = { id: number; calendar_id: number; summary: string; location: string; start: string; end: string; all_day: boolean; recurring: boolean; next: string | null };
export type StatsSlice = { id: number | null; name: string | null; color: string | null; minutes: number };
export type Stats = { total_minutes: number; by_category: StatsSlice[]; by_calendar: StatsSlice[]; by_weekday: number[] };
export type CountdownItem = { id: number; summary: string; start: string; days: number; all_day: boolean };
export type MeetingPoint = { title: string; minutes: number | null };
export type MeetingDecision = { text: string; quote: string; kind: "decision" | "task" | "question"; accepted: boolean; task_id: number | null };
export type MeetingNote = { event_id?: number; agenda: MeetingPoint[]; notes: string; transcript: string; decisions: MeetingDecision[]; updated_at?: string };
export type CaldavInfo = {
  url: string;
  path: string;
  username: string;
  calendars: { id: number; name: string; caldav: boolean; kind: string }[];
  passwords: { id: number; name: string; created_at: string; last_used_at: string | null }[];
};

const C = "/api/calendar";

export const useCalendarsList = () => useQuery({ queryKey: ["cal", "calendars"], queryFn: () => api<CalendarRow[]>(`${C}/calendars`) });

export const useView = (start: string, end: string, enabled = true) =>
  useQuery({
    queryKey: ["cal", "view", start, end],
    queryFn: () => api<ViewData>(`${C}/view?${new URLSearchParams({ start, end })}`),
    placeholderData: (previous) => previous,
    enabled,
  });

export const useEventDetail = (id: number | null) =>
  useQuery({ queryKey: ["cal", "event", id], queryFn: () => api<EventDetail>(`${C}/events/${id}`), enabled: id !== null });

export const useCategories = () => useQuery({ queryKey: ["cal", "categories"], queryFn: () => api<Category[]>(`${C}/categories`) });
export const useTemplates = () => useQuery({ queryKey: ["cal", "templates"], queryFn: () => api<Template[]>(`${C}/templates`) });
export const useCountdowns = () => useQuery({ queryKey: ["cal", "countdowns"], queryFn: () => api<CountdownItem[]>(`${C}/countdowns`), refetchInterval: 30 * 60_000 });
export const useCalHistory = () => useQuery({ queryKey: ["cal", "history"], queryFn: () => api<HistoryEntry[]>(`${C}/history?limit=50`) });
export const useTrash = () =>
  useQuery({ queryKey: ["cal", "trash"], queryFn: () => api<{ id: number; summary: string; start: string; calendar_id: number; deleted_at: string }[]>(`${C}/trash`) });
export const useCaldavInfo = () => useQuery({ queryKey: ["cal", "caldav"], queryFn: () => api<CaldavInfo>("/api/caldav/info") });
export const useStats = (start: string, end: string, enabled = true) =>
  useQuery({ queryKey: ["cal", "stats", start, end], queryFn: () => api<Stats>(`${C}/stats?${new URLSearchParams({ start, end })}`), enabled });
export const csvUrl = (start: string, end: string) => `${C}/export.csv?${new URLSearchParams({ start, end })}`;
export const useSearch = (q: string) =>
  useQuery({ queryKey: ["cal", "search", q], queryFn: () => api<SearchHit[]>(`${C}/search?${new URLSearchParams({ q })}`), enabled: q.trim().length >= 2 });

export const calApi = {
  createCalendar: (body: Partial<CalendarRow>) => api<CalendarRow>(`${C}/calendars`, { method: "POST", json: body }),
  patchCalendar: (id: number, body: Partial<CalendarRow>) => api<CalendarRow>(`${C}/calendars/${id}`, { method: "PATCH", json: body }),
  deleteCalendar: (id: number) => api(`${C}/calendars/${id}`, { method: "DELETE" }),
  share: (id: number, enable: boolean) => api<{ token: string | null; path: string | null }>(`${C}/calendars/${id}/share?enable=${enable}`, { method: "POST" }),
  importIcs: (id: number, ics: string) => api<{ events: number; skipped: number; errors: string[] }>(`${C}/calendars/${id}/import`, { method: "POST", json: { ics } }),
  importCsv: (id: number, text: string) => api<{ events: number; skipped: number; errors: string[] }>(`${C}/calendars/${id}/import.csv`, { method: "POST", json: { text } }),
  snooze: (id: number, minutes = 10, recurrenceId = "") => api<EventDetail>(`${C}/events/${id}/snooze`, { method: "POST", json: { minutes, recurrence_id: recurrenceId } }),
  meeting: (id: number) => api<MeetingNote>(`${C}/events/${id}/meeting`),
  saveMeeting: (id: number, body: Partial<MeetingNote>) => api<MeetingNote>(`${C}/events/${id}/meeting`, { method: "PUT", json: body }),
  extractMeeting: (id: number) => api<MeetingNote>(`${C}/events/${id}/meeting/extract`, { method: "POST" }),
  acceptMeeting: (id: number) => api<MeetingNote & { created_tasks: number }>(`${C}/events/${id}/meeting/accept`, { method: "POST" }),
  subscribe: (body: { url: string; name?: string; color?: string; refresh_minutes?: number }) => api<CalendarRow>(`${C}/subscriptions`, { method: "POST", json: body }),
  refresh: (id: number) => api<{ ok: boolean; error?: string }>(`${C}/calendars/${id}/refresh`, { method: "POST" }),
  createEvent: (body: Partial<EventInput>) => api<EventDetail>(`${C}/events`, { method: "POST", json: body }),
  updateEvent: (id: number, body: Partial<EventInput>, scope: Scope = "all", occurrence?: string) =>
    api<EventDetail>(`${C}/events/${id}?${new URLSearchParams({ scope, ...(occurrence ? { occurrence } : {}) })}`, { method: "PATCH", json: body }),
  deleteEvent: (id: number, scope: Scope = "all", occurrence?: string) =>
    api(`${C}/events/${id}?${new URLSearchParams({ scope, ...(occurrence ? { occurrence } : {}) })}`, { method: "DELETE" }),
  restore: (id: number) => api(`${C}/trash/${id}/restore`, { method: "POST" }),
  undo: (groupId: string) => api(`${C}/history/${groupId}/undo`, { method: "POST" }),
  quick: (text: string, calendarId?: number) => api<QuickPreview>(`${C}/quick`, { method: "POST", json: { text, calendar_id: calendarId } }),
  saveCategory: (body: Omit<Category, "id">, id?: number) => api<Category>(`${C}/categories${id ? `/${id}` : ""}`, { method: id ? "PATCH" : "POST", json: body }),
  deleteCategory: (id: number) => api(`${C}/categories/${id}`, { method: "DELETE" }),
  saveTemplate: (body: Omit<Template, "id">, id?: number) => api<Template>(`${C}/templates${id ? `/${id}` : ""}`, { method: id ? "PATCH" : "POST", json: body }),
  deleteTemplate: (id: number) => api(`${C}/templates/${id}`, { method: "DELETE" }),
  createAppPassword: (name: string) => api<{ id: number; name: string; username: string; password: string }>("/api/caldav/passwords", { method: "POST", json: { name } }),
  deleteAppPassword: (id: number) => api(`/api/caldav/passwords/${id}`, { method: "DELETE" }),
};

/** Zapis z obsługą błędu; po nim odświeża kalendarz, pulpit i powiadomienia. */
export function useCalActions() {
  const client = useQueryClient();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run<R>(fn: () => Promise<R>): Promise<R | undefined> {
    setPending(true);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return undefined;
    } finally {
      setPending(false);
      await client.invalidateQueries({ queryKey: ["cal"] });
      client.invalidateQueries({ queryKey: ["notify"] });
    }
  }

  return { run, pending, error, setError };
}

// --- czas w strefie użytkownika ---------------------------------------------------------------------

const partsFormat = new Map<string, Intl.DateTimeFormat>();

function formatter(tz: string): Intl.DateTimeFormat {
  let f = partsFormat.get(tz);
  if (!f) {
    f = new Intl.DateTimeFormat("en-CA", { timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
    partsFormat.set(tz, f);
  }
  return f;
}

/** Chwila → dzień i minuta doby w strefie (np. 14:30 = 870). */
export function zoned(value: string | Date, tz: string): { day: Day; minutes: number } {
  const parts = formatter(tz).formatToParts(typeof value === "string" ? new Date(value) : value);
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "00";
  return { day: `${get("year")}-${get("month")}-${get("day")}`, minutes: Number(get("hour")) * 60 + Number(get("minute")) };
}

/** Lokalny czas „RRRR-MM-DDTHH:MM:SS” (bez strefy) z dnia i minut. */
export function localString(day: Day, minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return `${day}T${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:00`;
}

/** Czas lokalny wydarzenia (start/end z API) w strefie widoku. */
export function toLocal(value: string, tz: string): string {
  if (value.length === 10) return value;
  const { day, minutes } = zoned(value, tz);
  return localString(day, minutes);
}

/** Czas lokalny (dzień + minuty) w strefie → konkretna chwila. */
export function instantFor(day: Day, minutes: number, tz: string): Date {
  const guess = new Date(`${localString(day, minutes)}Z`);
  // Różnica między „zegarem ściennym” w strefie a UTC dla tej chwili (dwa kroki: poprawnie także przy zmianie czasu).
  let result = guess;
  for (let i = 0; i < 2; i++) {
    const z = zoned(result, tz);
    const wall = new Date(`${localString(z.day, z.minutes)}Z`).getTime();
    result = new Date(result.getTime() - (wall - guess.getTime()));
  }
  return result;
}

export function occurrenceKey(o: Pick<Occurrence, "id" | "recurrence_id">): string {
  return `${o.id}:${o.recurrence_id}`;
}
