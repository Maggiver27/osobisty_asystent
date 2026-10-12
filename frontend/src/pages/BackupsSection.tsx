import { useQuery, useQueryClient } from "@tanstack/react-query";
import { DatabaseBackup, Download } from "lucide-react";
import { useEffect, useState } from "react";

import { ErrorText, Field, Section } from "../components/Form";
import { api } from "../lib/api";
import { formatShortDate, formatTime } from "../lib/format";
import { useLang, useT, type TranslationKey } from "../lib/i18n";
import { useUpdateSettings } from "../lib/queries";
import type { Backups, Settings } from "../lib/types";

const useBackups = () => useQuery({ queryKey: ["backups"], queryFn: () => api<Backups>("/api/backups") });

function size(bytes: number): string {
  return bytes > 1_048_576 ? `${(bytes / 1_048_576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} kB`;
}

/** Kopie bazy: automatyczna co dobę, ręczna na żądanie, druga lokalizacja (np. inny dysk albo folder OneDrive). */
export function BackupsSection({ settings, tz }: { settings: Settings; tz: string }) {
  const t = useT();
  const lang = useLang();
  const client = useQueryClient();
  const update = useUpdateSettings();
  const backups = useBackups();
  const [keep, setKeep] = useState(settings["backup.keep"]);
  const [copyTo, setCopyTo] = useState(settings["backup.copy_to"]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setKeep(settings["backup.keep"]);
    setCopyTo(settings["backup.copy_to"]);
  }, [settings]);

  async function run(action: () => Promise<unknown>) {
    setError(null);
    setBusy(true);
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("common.error"));
    } finally {
      setBusy(false);
      client.invalidateQueries({ queryKey: ["backups"] });
    }
  }

  return (
    <Section title={t("backup.title")} note={t("backup.note")}>
      <div className="grid gap-3 sm:grid-cols-[120px_1fr]">
        <Field label={t("backup.keep")}>
          <input className="input" type="number" min={1} max={365} value={keep} onChange={(e) => setKeep(Number(e.target.value))} />
        </Field>
        <Field label={t("backup.copyTo")} hint={t("backup.copyToHint")}>
          <input className="input" value={copyTo} placeholder="D:\Kopie\Asystent" onChange={(e) => setCopyTo(e.target.value)} />
        </Field>
      </div>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn-primary" disabled={busy} onClick={() => run(() => update.mutateAsync({ "backup.keep": keep, "backup.copy_to": copyTo }))}>
          {t("common.save")}
        </button>
        <button type="button" className="btn-ghost" disabled={busy} onClick={() => run(() => api("/api/backups", { method: "POST" }))}>
          <DatabaseBackup className="h-4 w-4" /> {t("backup.now")}
        </button>
      </div>
      <ErrorText>{error ?? backups.data?.last_error}</ErrorText>
      {backups.data && (
        <>
          <p className="text-[12px] text-text-dim">{t("backup.where", { dir: backups.data.directory })}</p>
          {backups.data.items.length === 0 && <p className="text-[12.5px] text-text-dim">{t("backup.none")}</p>}
          <ul className="max-h-56 space-y-1 overflow-y-auto" data-testid="backups">
            {backups.data.items.map((b) => (
              <li key={b.name} className="flex items-center gap-2 text-[12.5px]">
                <span className="w-32 shrink-0 text-text-dim">
                  {formatShortDate(b.created, tz, lang)} {formatTime(b.created, tz, lang)}
                </span>
                <span className="flex-1 truncate">{t(`backup.label.${b.label}` as TranslationKey) || b.label}</span>
                <span className="text-text-mute">{size(b.size)}</span>
                <a className="icon-btn" href={`/api/backups/${b.name}`} download aria-label={t("backup.download")} title={t("backup.download")}>
                  <Download className="h-4 w-4" />
                </a>
              </li>
            ))}
          </ul>
          <p className="text-[12px] text-text-mute">{t("backup.restore")}</p>
        </>
      )}
    </Section>
  );
}
