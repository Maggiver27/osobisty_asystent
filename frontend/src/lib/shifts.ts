// Grafik zmian: typy odpowiedzi /api/shifts i zapytania. Każda zmiana odświeża wszystko, co zaczyna się od „shifts”.

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "./api";
import type { Day } from "./days";

export type Kind = "work" | "on_call" | "training" | "leave" | "sick" | "off";
export const KINDS: Kind[] = ["work", "on_call", "training", "leave", "sick", "off"];
export const TIMED_KINDS: Kind[] = ["work", "on_call", "training"];

export type WeekdayTimes = { weekday: number; start: string; end: string };

export type ShiftType = {
  id: number;
  calendar_id: number;
  code: string;
  name: string;
  kind: Kind;
  start: string | null;
  end: string | null;
  break_minutes: number;
  break_paid: boolean;
  color: string;
  icon: string;
  alarm_minutes: number | null;
  weekday_times: WeekdayTimes[];
  rate: number | null;
  sort_order: number;
};

export type ShiftTypeInput = Omit<ShiftType, "id" | "calendar_id" | "sort_order">;

export type Roster = { id: number; calendar_id: number; pattern: string; anchor: Day; valid_from: Day; valid_to: Day | null; note: string };

export type HolidayRegion = "england-and-wales" | "poland" | "none";

export type ShiftCalendar = {
  id: number;
  name: string;
  owner: "me" | "other";
  color: string;
  timezone: string;
  holiday_region: HolidayRegion;
  sort_order: number;
  share_token: string | null;
  types: ShiftType[];
  rosters: Roster[];
};

export type CalendarInput = Pick<ShiftCalendar, "name" | "owner" | "color" | "timezone" | "holiday_region">;

export type ShiftInstance = {
  calendar_id: number;
  day: Day;
  code: string;
  name: string;
  kind: Kind;
  color: string;
  icon: string;
  start: string | null;
  end: string | null;
  minutes: number;
  worked_minutes: number;
  source: "pattern" | "override";
  override_id: number | null;
  mode: "replace" | "add" | null;
  note: string;
  custom_times: boolean;
  swap: "took" | "gave" | null;
  counterpart: string;
};

export type Holiday = { date: Day; name_pl: string; name_en: string; region: string };
export type DayNote = { id: number; text: string; reminder_time: string | null };
export type ScheduleDay = { date: Day; shifts: ShiftInstance[]; holidays: Holiday[]; note: DayNote | null };
export type RestWarning = { type: "rest"; calendar_id: number; day: Day; rest_minutes: number };
export type Schedule = { from: Day; to: Day; days: ScheduleDay[]; warnings: RestWarning[] };

export type ShiftNow = {
  current: ShiftInstance | null;
  next: ShiftInstance | null;
  off_block: { day: number; of: number; from: Day; to: Day } | null;
};

export type Template = { key: string; name: string; pattern: string };
export type PreviewDay = { day: Day; code: string; name: string; kind: Kind; color: string; start: string | null; end: string | null };

export type Stats = {
  calendar_id: number;
  from: Day;
  to: Day;
  shifts: number;
  worked_minutes: number;
  nights: number;
  weekend_shifts: number;
  holiday_shifts: number;
  overtime_minutes: number;
  on_call_minutes: number;
  leave_days: number;
  sick_days: number;
  days_by_code: Record<string, number>;
  pay: { currency: string; gross: number; minutes: Record<string, number> } | null;
};

export type PayRule = {
  id: number;
  calendar_id: number;
  valid_from: Day;
  currency: string;
  base_rate: number;
  night_start: string;
  night_end: string;
  night_multiplier: number;
  weekend_multiplier: number;
  holiday_multiplier: number;
  overtime_multiplier: number;
};
export type PayRuleInput = Omit<PayRule, "id" | "calendar_id">;

export type Allowance = { id: number; calendar_id: number; year_start: Day; unit: "days" | "hours"; amount: number; carried_over: number; hours_per_day: number };
export type AllowanceInput = Omit<Allowance, "id" | "calendar_id">;
export type LeaveStatus = {
  unit: "days" | "hours";
  year_start: Day;
  year_end: Day;
  entitlement: number;
  carried_over: number;
  used: number;
  planned: number;
  remaining: number;
  hours_per_day: number;
};
export type LeaveInfo = { status: LeaveStatus | null; allowances: Allowance[] };

export type SwapEntry = { person: string; balance: number; history: { day: Day; swap: "took" | "gave"; code: string }[] };
export type HistoryEntry = { group_id: string; summary: string; source: string; at: string; undone: boolean; changes: number };

export type OverrideInput = {
  first: Day;
  last?: Day;
  code: string;
  mode?: "replace" | "add";
  start?: string | null;
  end?: string | null;
  note?: string;
  swap?: "took" | "gave" | null;
  counterpart?: string;
};

const S = "/api/shifts";

export const useCalendars = () => useQuery({ queryKey: ["shifts", "calendars"], queryFn: () => api<ShiftCalendar[]>(`${S}/calendars`) });

export const useSchedule = (start: Day, end: Day, calendars?: number[], enabled = true) =>
  useQuery({
    enabled,
    queryKey: ["shifts", "schedule", start, end, calendars?.join(",") ?? "all"],
    queryFn: () => {
      const params = new URLSearchParams({ start, end, ...(calendars ? { calendars: calendars.join(",") } : {}) });
      return api<Schedule>(`${S}/schedule?${params}`);
    },
    placeholderData: (previous) => previous,
  });

export const useShiftNow = () => useQuery({ queryKey: ["shifts", "now"], queryFn: () => api<ShiftNow>(`${S}/now`), refetchInterval: 60_000 });

export const useTemplates = () => useQuery({ queryKey: ["shifts", "templates"], queryFn: () => api<Template[]>(`${S}/templates`), staleTime: Infinity });

export const useStats = (calendarId: number, start: Day, end: Day) =>
  useQuery({
    queryKey: ["shifts", "stats", calendarId, start, end],
    queryFn: () => api<Stats>(`${S}/calendars/${calendarId}/stats?${new URLSearchParams({ start, end })}`),
  });

export const usePayRules = (calendarId: number) =>
  useQuery({ queryKey: ["shifts", "pay", calendarId], queryFn: () => api<PayRule[]>(`${S}/calendars/${calendarId}/pay-rules`) });

export const useLeave = (calendarId: number) =>
  useQuery({ queryKey: ["shifts", "leave", calendarId], queryFn: () => api<LeaveInfo>(`${S}/calendars/${calendarId}/leave`) });

export const useSwaps = (calendarId: number) =>
  useQuery({ queryKey: ["shifts", "swaps", calendarId], queryFn: () => api<SwapEntry[]>(`${S}/calendars/${calendarId}/swaps`) });

export const useShiftHistory = () => useQuery({ queryKey: ["shifts", "history"], queryFn: () => api<HistoryEntry[]>(`${S}/history?limit=50`) });

export async function previewPattern(body: { pattern: string; types: ShiftTypeInput[]; anchor: Day; start: Day; days: number; timezone: string }) {
  return api<PreviewDay[]>(`${S}/preview`, { method: "POST", json: body });
}

/** Zapisy grafiku (bez stanu); w komponentach wołane przez useShiftActions().run. */
export const shiftApi = {
  setup: (body: { calendar: CalendarInput; types: ShiftTypeInput[]; pattern: string | null; anchor: Day | null }) =>
    api<ShiftCalendar>(`${S}/setup`, { method: "POST", json: body }),
  patchCalendar: (id: number, body: Partial<CalendarInput>) => api<ShiftCalendar>(`${S}/calendars/${id}`, { method: "PATCH", json: body }),
  deleteCalendar: (id: number) => api(`${S}/calendars/${id}`, { method: "DELETE" }),
  addType: (calendarId: number, body: ShiftTypeInput) => api<ShiftType>(`${S}/calendars/${calendarId}/types`, { method: "POST", json: body }),
  patchType: (calendarId: number, typeId: number, body: Partial<ShiftTypeInput>) =>
    api<ShiftType>(`${S}/calendars/${calendarId}/types/${typeId}`, { method: "PATCH", json: body }),
  deleteType: (typeId: number) => api(`${S}/types/${typeId}`, { method: "DELETE" }),
  setPattern: (calendarId: number, body: { pattern: string; anchor: Day; valid_from: Day; note: string }) =>
    api<Roster>(`${S}/calendars/${calendarId}/pattern`, { method: "POST", json: body }),
  endPattern: (calendarId: number, lastDay: Day) => api(`${S}/calendars/${calendarId}/pattern/end?last_day=${lastDay}`, { method: "POST" }),
  addOverrides: (calendarId: number, body: OverrideInput) => api(`${S}/calendars/${calendarId}/overrides`, { method: "POST", json: body }),
  deleteOverride: (overrideId: number) => api(`${S}/overrides/${overrideId}`, { method: "DELETE" }),
  clearDay: (calendarId: number, day: Day) => api(`${S}/calendars/${calendarId}/days/${day}`, { method: "DELETE" }),
  saveNote: (day: Day, text: string, reminder: string | null) => api(`${S}/notes/${day}`, { method: "PUT", json: { text, reminder_time: reminder } }),
  savePayRule: (calendarId: number, body: PayRuleInput) => api<PayRule>(`${S}/calendars/${calendarId}/pay-rules`, { method: "PUT", json: body }),
  deletePayRule: (ruleId: number) => api(`${S}/pay-rules/${ruleId}`, { method: "DELETE" }),
  saveAllowance: (calendarId: number, body: AllowanceInput) => api<Allowance>(`${S}/calendars/${calendarId}/leave`, { method: "PUT", json: body }),
  share: (calendarId: number, enable: boolean) =>
    api<{ token: string | null; path: string | null }>(`${S}/calendars/${calendarId}/share?enable=${enable}`, { method: "POST" }),
  undo: (groupId: string) => api(`${S}/history/${groupId}/undo`, { method: "POST" }),
  importJson: (data: unknown) => api<{ calendars: number; overrides: number; notes: number }>(`${S}/import.json`, { method: "POST", json: data }),
};

/** Wykonuje zapis, pokazuje błąd z serwera i odświeża grafik oraz stan powiadomień. */
export function useShiftActions() {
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
      await client.invalidateQueries({ queryKey: ["shifts"] });
      client.invalidateQueries({ queryKey: ["notify"] });
    }
  }

  return { run, pending, error, setError };
}

export function typeInput(t: ShiftType): ShiftTypeInput {
  const { id: _id, calendar_id: _c, sort_order: _s, ...rest } = t;
  return rest;
}

export const DEFAULT_TYPES: ShiftTypeInput[] = [
  { code: "D", name: "Dzień", kind: "work", start: "06:00", end: "18:00", break_minutes: 30, break_paid: false, color: "#38bdf8", icon: "", alarm_minutes: 60, weekday_times: [], rate: null },
  { code: "N", name: "Noc", kind: "work", start: "18:00", end: "06:00", break_minutes: 30, break_paid: false, color: "#a855f7", icon: "", alarm_minutes: 60, weekday_times: [], rate: null },
  { code: "U", name: "Urlop", kind: "leave", start: null, end: null, break_minutes: 0, break_paid: false, color: "#22c55e", icon: "", alarm_minutes: null, weekday_times: [], rate: null },
  { code: "C", name: "L4", kind: "sick", start: null, end: null, break_minutes: 0, break_paid: false, color: "#ef4444", icon: "", alarm_minutes: null, weekday_times: [], rate: null },
];
