import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "./api";

const B = "/api/library";

export type LibraryKind =
  | "note"
  | "document"
  | "memory"
  | "decision"
  | "research"
  | "learning"
  | "agent"
  | "contact"
  | "shopping"
  | "trip"
  | "health"
  | "home";

export type LibraryItem = {
  id: number;
  kind: LibraryKind;
  title: string;
  body: string;
  extra: Record<string, string | boolean>;
  updated_at: string;
};

export type SearchHit = { source: string; kind: string; id: number; title: string; snippet: string };

export const libraryApi = {
  list: (kind: LibraryKind) => api<LibraryItem[]>(`${B}?kind=${kind}`),
  search: (q: string) => api<{ hits: SearchHit[] }>(`${B}/search?q=${encodeURIComponent(q)}`),
  create: (body: { kind: LibraryKind; title: string; body: string; extra: Record<string, string | boolean> }) => api<LibraryItem>(B, { method: "POST", json: body }),
  update: (id: number, body: { title?: string; body?: string; extra?: Record<string, string | boolean> }) => api<LibraryItem>(`${B}/${id}`, { method: "PATCH", json: body }),
  remove: (id: number) => api(`${B}/${id}`, { method: "DELETE" }),
};

export function useLibrary(kind: LibraryKind) {
  return useQuery({ queryKey: ["library", kind], queryFn: () => libraryApi.list(kind) });
}

export function useLibraryActions() {
  const client = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  async function run<R>(fn: () => Promise<R>): Promise<R | undefined> {
    setError(null);
    try {
      const result = await fn();
      await client.invalidateQueries({ queryKey: ["library"] });
      return result;
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return undefined;
    }
  }
  return { run, error };
}
