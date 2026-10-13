export type Settings = {
  "profile.name": string;
  "ui.language": "pl" | "en";
  "ui.theme": "dark" | "light";
  "ui.wallpaper": "sunset" | "night" | "dawn" | "plain";
  "location.name": string;
  "location.latitude": number;
  "location.longitude": number;
  "location.timezone": string;
  "ai.mode": "local" | "hybrid" | "cloud";
  "ai.model": string;
  "ai.vision_model": string;
  "ai.protocol": "auto" | "native" | "json";
  "ai.permissions": Record<"tasks" | "calendar" | "shifts" | "planner" | "reminders" | "library" | "delete", "off" | "ask" | "auto">;
  "ai.style": "short" | "detailed";
  "ai.briefing_ai": boolean;
  "ai.cloud_key": string;
  "ai.cloud_model": "claude-opus-5-5" | "claude-sonnet-5-5" | "claude-haiku-5-5";
  "ai.cloud_limit_usd": number;
  "dashboard.cards": { id: CardId; visible: boolean }[];
  "notify.ntfy_server": string;
  "notify.ntfy_topic": string;
  "notify.ntfy_token": string;
  "notify.shift_alarms": boolean;
  "notify.tomorrow": boolean;
  "notify.tomorrow_time": string;
  "notify.tomorrow_off_days": boolean;
  "notify.note_reminders": boolean;
  "notify.event_reminders": boolean;
  "calendar.week_start": "monday" | "sunday";
  "calendar.default_view": "day" | "3days" | "week" | "workweek" | "month" | "year" | "agenda";
  "calendar.second_timezone": string;
  "calendar.sleep_after_night": string;
  "calendar.show_shifts": boolean;
  "calendar.holidays": ("england-and-wales" | "poland")[];
  "calendar.week_numbers": boolean;
  "calendar.days_count": number;
  "notify.task_reminders": boolean;
  "tasks.default_time": string;
  "tasks.quiet_on_shift": boolean;
  "tasks.default_view": "today" | "upcoming" | "inbox" | "my_day" | "next";
  "planner.day_start": string;
  "planner.day_end": string;
  "planner.max_minutes_workday": number;
  "planner.max_minutes_offday": number;
  "planner.commute_minutes": number;
  "planner.min_block": number;
  "planner.focus": "morning" | "afternoon" | "evening" | "any";
  "backup.keep": number;
  "backup.copy_to": string;
};

export type BackupItem = { name: string; label: string; created: string; size: number };
export type Backups = { directory: string; copy_to: string; keep: number; last_error: string | null; items: BackupItem[] };

export type NotifyItem = { key: string; kind: string; fire_at: string; title: string; body: string; status: string; error: string | null };
export type NotifyStatus = {
  enabled: boolean;
  server: string;
  topic: string;
  subscribe_url: string | null;
  last_sync: string | null;
  last_error: string | null;
  upcoming: NotifyItem[];
  recent: NotifyItem[];
};

export type CardId =
  | "briefing"
  | "agenda"
  | "tasks"
  | "inbox"
  | "next_meeting"
  | "commitments"
  | "smart_planning"
  | "shifts"
  | "activity";

export type SettingChange = {
  id: number;
  key: string;
  old_value: unknown;
  new_value: unknown;
  source: string;
  reverts_id: number | null;
  changed_at: string;
};

export type HealthCheck = { id: string; status: "ok" | "warn" | "error" | "off"; detail: string; critical: boolean };
export type Health = { local: boolean; private: boolean; ready: boolean; ai_mode: string; version: string; checks: HealthCheck[] };

export type Weather =
  | { available: false; location: string }
  | {
      available: true;
      stale: boolean;
      location: string;
      current: { temperature: number; code: number; is_day: boolean; wind: number | null };
      daily: { date: string; code: number; max: number; min: number; precipitation: number | null }[];
    };

export type AgendaItem = { start: string; end: string; title: string; subtitle: string; color: string; video?: string };
export type TaskItem = { title: string; priority: "high" | "normal" | "low"; due: string; status: "due_today" | "in_progress" | "done" | "not_started" };
export type Message = { from: string; subject: string; preview: string; time: string; unread: boolean; attachment: boolean };
export type Commitment = { title: string; detail: string; due: string };

export type Dashboard = {
  demo: boolean;
  briefing: { priorities: number; meetings: number; follow_ups: number; new_messages: number; progress: number; message: string };
  agenda: AgendaItem[];
  tasks: TaskItem[];
  inbox: { counts: { important: number; others: number; drafts: number }; messages: Message[] };
  next_meeting: {
    id?: number;
    title: string;
    start: string;
    end: string;
    platform: string;
    join_url: string;
    location: string;
    participants: string[];
    files: number;
    description: string;
    agenda: { title: string; minutes: number | null }[];
    notes?: string;
    decisions?: { text: string; quote?: string; kind: string; accepted?: boolean }[];
  } | null;
  commitments: { mine: Commitment[]; waiting: Commitment[]; follow_ups: Commitment[] };
  smart_planning: { suggestions: string[]; focus: { start: string; end: string; reason: string } | null };
  activity: { time: string; title: string; detail: string; kind: string; needs_review?: boolean }[];
};

export type Session = { id: number; current: boolean; user_agent: string; ip: string; created_at: string; last_seen_at: string };
