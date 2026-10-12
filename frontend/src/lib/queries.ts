import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "./api";
import type { Dashboard, Health, Session, SettingChange, Settings, Weather } from "./types";

export type AuthStatus = { configured: boolean; authenticated: boolean };

export const useAuthStatus = () => useQuery({ queryKey: ["auth"], queryFn: () => api<AuthStatus>("/api/auth/status"), staleTime: 60_000 });

export const useSettings = () => useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("/api/settings"), staleTime: 60_000 });

export function useUpdateSettings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (changes: Partial<Settings>) => api<{ settings: Settings; changes: SettingChange[] }>("/api/settings", { method: "PUT", json: changes }),
    onSuccess: (data) => {
      client.setQueryData(["settings"], data.settings);
      client.invalidateQueries({ queryKey: ["settings-history"] });
      client.invalidateQueries({ queryKey: ["weather"] });
      client.invalidateQueries({ queryKey: ["health"] });
      client.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export const useSettingsHistory = () =>
  useQuery({ queryKey: ["settings-history"], queryFn: () => api<SettingChange[]>("/api/settings/history?limit=50") });

export function useUndoSetting() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<{ settings: Settings }>(`/api/settings/history/${id}/undo`, { method: "POST" }),
    onSuccess: (data) => {
      client.setQueryData(["settings"], data.settings);
      client.invalidateQueries({ queryKey: ["settings-history"] });
    },
  });
}

export const useHealth = () => useQuery({ queryKey: ["health"], queryFn: () => api<Health>("/api/health"), refetchInterval: 30_000 });

export const useWeather = () =>
  useQuery({ queryKey: ["weather"], queryFn: () => api<Weather>("/api/weather"), refetchInterval: 15 * 60_000, staleTime: 10 * 60_000 });

export const useDashboard = () => useQuery({ queryKey: ["dashboard"], queryFn: () => api<Dashboard>("/api/dashboard"), refetchInterval: 60_000 });

export const useSessions = () => useQuery({ queryKey: ["sessions"], queryFn: () => api<Session[]>("/api/auth/sessions") });
