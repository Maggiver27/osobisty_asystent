// Asystent AI (etap 5): typy odpowiedzi /api/ai, zapytania i zapisy.

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "./api";

export type AiCategory = "tasks" | "calendar" | "shifts" | "planner" | "reminders" | "library" | "delete";
export type AiPermission = "off" | "ask" | "auto";
export type ActionStatus = "pending" | "executed" | "rejected" | "failed" | "expired";

export type AiAction = {
  id: number;
  conversation_id: number | null;
  tool: string;
  category: AiCategory;
  preview: string;
  params: Record<string, unknown>;
  content_hash: string;
  status: ActionStatus;
  result: Record<string, unknown> | null;
  reason: string;
  created_at: string;
  expires_at: string;
  decided_at: string | null;
};

export type ToolUse = { tool: string; args?: Record<string, unknown>; source?: string | null; error?: string; denied?: boolean; action_id?: number; status?: ActionStatus; preview?: string };

export type ChatReply = {
  conversation_id: number;
  answer: string;
  tools: ToolUse[];
  sources?: string[];
  actions: AiAction[];
  model: string | null;
  provider?: string | null;
  error?: string;
};

export type AiMessage = {
  id: number;
  role: "user" | "assistant";
  content: string;
  data: { tools?: ToolUse[]; sources?: string[]; model?: string | null; provider?: string | null; actions?: number[]; error?: boolean } | null;
  created_at: string;
};

export type Conversation = { id: number; title: string; channel: string; updated_at: string };
export type ConversationDetail = { id: number; title: string; messages: AiMessage[]; actions: AiAction[] };

export type OllamaModel = { name: string; size: number | null; family: string | null; parameters: string | null };
export type AiStatus = {
  mode: "local" | "hybrid" | "cloud";
  model: string;
  vision_model: string;
  cloud_configured: boolean;
  cloud_model: string;
  cost_month_usd: number;
  cost_day_usd: number;
  cost_limit_usd: number;
  pending_actions: number;
  ollama: boolean;
  models: OllamaModel[];
  loaded: { name: string; size_vram: number | null; expires_at: string | null }[];
  active_model: string | null;
  vision_available?: boolean;
  error?: string;
};

export type AiLogEntry = { id: number; at: string; kind: "chat" | "proposal" | "executed" | "rejected" | "failed" | "error"; title: string; detail: string; data: Record<string, unknown> };

export type BriefingFacts = {
  day: string;
  shift_now: { name: string; end: string } | null;
  shift_next: { name: string; start: string } | null;
  after_night: boolean;
  events: number;
  meetings: number;
  tasks: number;
  done_today: number;
  overdue: number;
  top3: string[];
  free_minutes: number;
  overloaded: boolean;
};
export type Briefing = { facts: BriefingFacts; text: string; ai: boolean };

export type NextAction = { zrodlo: string; rada?: string; minut_do_zmiany?: number | null; po_nocce?: boolean; propozycje?: { id: number; tytul: string; priorytet: string; szacunek_min: number | null; energia: string | null; termin: string | null }[] };

export type RotaRow = { day: string; code: string; current: string; changed: boolean };
export type RotaPreview = { calendar_id: number; model: string; note: string | null; rows: RotaRow[]; problems: string[]; mode: string };

export const CATEGORIES: AiCategory[] = ["tasks", "calendar", "shifts", "planner", "reminders", "library", "delete"];

export const useAiStatus = (enabled = true) => useQuery({ queryKey: ["ai", "status"], queryFn: () => api<AiStatus>("/api/ai/status"), refetchInterval: 60_000, enabled });
export const useConversations = () => useQuery({ queryKey: ["ai", "conversations"], queryFn: () => api<Conversation[]>("/api/ai/conversations") });
export const useConversation = (id: number | null) =>
  useQuery({ queryKey: ["ai", "conversation", id], queryFn: () => api<ConversationDetail>(`/api/ai/conversations/${id}`), enabled: id !== null });
export const useAiActions = (status: ActionStatus | "" = "pending") =>
  useQuery({ queryKey: ["ai", "actions", status], queryFn: () => api<AiAction[]>(`/api/ai/actions?status=${status}`), refetchInterval: status === "pending" ? 30_000 : false });
export const useAiLog = (limit = 50) => useQuery({ queryKey: ["ai", "log", limit], queryFn: () => api<AiLogEntry[]>(`/api/ai/log?limit=${limit}`) });
export const useBriefing = () => useQuery({ queryKey: ["ai", "briefing"], queryFn: () => api<Briefing>("/api/ai/briefing"), staleTime: 5 * 60_000, refetchInterval: 15 * 60_000 });
export const useNextAction = () => useQuery({ queryKey: ["ai", "next"], queryFn: () => api<NextAction>("/api/ai/next"), staleTime: 60_000 });

export const aiApi = {
  chat: (text: string, conversation_id: number | null, cloud = false) => api<ChatReply>("/api/ai/chat", { method: "POST", json: { text, conversation_id, cloud } }),
  approve: (action: AiAction) => api<AiAction>(`/api/ai/actions/${action.id}/approve`, { method: "POST", json: { content_hash: action.content_hash } }),
  reject: (id: number) => api<AiAction>(`/api/ai/actions/${id}/reject`, { method: "POST" }),
  deleteConversation: (id: number) => api<{ deleted: number }>(`/api/ai/conversations/${id}`, { method: "DELETE" }),
  verifyLog: () => api<{ ok: boolean; entries: number; broken_at?: number }>("/api/ai/log/verify"),
  rotaPhoto: (calendar_id: number, image: string, month: string | null, cloud = false) => api<RotaPreview>("/api/ai/rota-photo", { method: "POST", json: { calendar_id, image, month, cloud } }),
  rotaApply: (calendar_id: number, rows: RotaRow[]) => api<{ days: number }>("/api/ai/rota-photo/apply", { method: "POST", json: { calendar_id, rows } }),
};

/** Wywołanie zapisu z błędem do pokazania i odświeżeniem wszystkiego, co asystent mógł zmienić. */
export function useAiRun() {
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
      client.invalidateQueries({ queryKey: ["ai"] });
      client.invalidateQueries({ queryKey: ["tasks"] });
      client.invalidateQueries({ queryKey: ["cal"] });
      client.invalidateQueries({ queryKey: ["shifts"] });
      client.invalidateQueries({ queryKey: ["notify"] });
    }
  }

  return { run, pending, error, setError };
}

/** Plik obrazu → base64 bez nagłówka (zdjęcia z telefonu zmniejszamy, żeby zmieściły się w limicie i szybciej szły do modelu). */
export async function imageToBase64(file: File, maxSide = 2000): Promise<string> {
  const raw = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
    if (scale >= 1 && file.size < 4 * 1024 * 1024) return raw.split(",", 2)[1];
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", 0.9).split(",", 2)[1];
  } catch {
    return raw.split(",", 2)[1];
  }
}
