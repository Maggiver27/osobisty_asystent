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
  "dashboard.cards": { id: CardId; visible: boolean }[];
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
    title: string;
    start: string;
    end: string;
    platform: string;
    join_url: string;
    location: string;
    participants: string[];
    files: number;
    description: string;
    agenda: { title: string; minutes: number }[];
  } | null;
  commitments: { mine: Commitment[]; waiting: Commitment[]; follow_ups: Commitment[] };
  smart_planning: { suggestions: string[]; focus: { start: string; end: string; reason: string } | null };
  activity: { time: string; title: string; detail: string; kind: string; needs_review?: boolean }[];
};

export type Session = { id: number; current: boolean; user_agent: string; ip: string; created_at: string; last_seen_at: string };
