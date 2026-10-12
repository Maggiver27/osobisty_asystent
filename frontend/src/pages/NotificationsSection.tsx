import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BellRing, RefreshCw, Shuffle } from "lucide-react";
import { useEffect, useState } from "react";

import { ErrorText, Field, Section, Toggle } from "../components/Form";
import { api } from "../lib/api";
import { formatShortDate, formatTime } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import { useUpdateSettings } from "../lib/queries";
import type { NotifyStatus, Settings } from "../lib/types";

const useNotifyStatus = () => useQuery({ queryKey: ["notify", "status"], queryFn: () => api<NotifyStatus>("/api/notify/status"), refetchInterval: 60_000 });

/** Powiadomienia na telefon przez ntfy: alarmy przed zmianą, „Jutro: …”, przypomnienia z notatek. */
export function NotificationsSection({ settings, tz }: { settings: Settings; tz: string }) {
  const t = useT();
  const lang = useLang();
  const client = useQueryClient();
  const update = useUpdateSettings();
  const status = useNotifyStatus();
  const [server, setServer] = useState(settings["notify.ntfy_server"]);
  const [topic, setTopic] = useState(settings["notify.ntfy_topic"]);
  const [token, setToken] = useState(settings["notify.ntfy_token"]);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    setServer(settings["notify.ntfy_server"]);
    setTopic(settings["notify.ntfy_topic"]);
    setToken(settings["notify.ntfy_token"]);
  }, [settings]);

  const refresh = () => client.invalidateQueries({ queryKey: ["notify"] });

  async function run(action: () => Promise<unknown>, ok?: string) {
    setMessage(null);
    try {
      await action();
      if (ok) setMessage({ ok: true, text: ok });
    } catch (e) {
      setMessage({ ok: false, text: e instanceof Error ? e.message : t("common.error") });
    } finally {
      refresh();
    }
  }

  const saveChannel = () => run(() => update.mutateAsync({ "notify.ntfy_server": server, "notify.ntfy_topic": topic, "notify.ntfy_token": token }), t("common.saved"));
  const setNow = (changes: Partial<Settings>) => run(() => update.mutateAsync(changes));
  const s = status.data;

  return (
    <Section title={t("notify.title")} note={t("notify.note")}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={t("notify.topic")} hint={t("notify.topicHint")}>
          <div className="flex gap-2">
            <input className="input font-mono" value={topic} maxLength={64} onChange={(e) => setTopic(e.target.value.replace(/[^-_A-Za-z0-9]/g, ""))} />
            <button
              type="button"
              className="icon-btn h-[38px] w-[38px] shrink-0"
              title={t("notify.randomTopic")}
              aria-label={t("notify.randomTopic")}
              onClick={() => run(() => api("/api/notify/topic", { method: "POST" }).then(() => client.invalidateQueries({ queryKey: ["settings"] })))}
            >
              <Shuffle className="h-4 w-4" />
            </button>
          </div>
        </Field>
        <Field label={t("notify.server")}>
          <input className="input" value={server} onChange={(e) => setServer(e.target.value)} />
        </Field>
        <Field label={t("notify.token")} hint={t("notify.tokenHint")}>
          <input className="input" type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} />
        </Field>
      </div>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn-primary" onClick={saveChannel}>
          {t("common.save")}
        </button>
        <button type="button" className="btn-ghost" disabled={!settings["notify.ntfy_topic"]} onClick={() => run(() => api("/api/notify/test", { method: "POST" }), t("notify.testSent"))}>
          <BellRing className="h-4 w-4" /> {t("notify.test")}
        </button>
        <button type="button" className="btn-ghost" disabled={!settings["notify.ntfy_topic"]} onClick={() => run(() => api("/api/notify/sync", { method: "POST" }))}>
          <RefreshCw className="h-4 w-4" /> {t("notify.sync")}
        </button>
      </div>
      {message && <p className={`text-[12.5px] ${message.ok ? "text-ok" : "text-hot"}`}>{message.text}</p>}
      {s?.subscribe_url && <p className="text-[12.5px] text-text-dim">{t("notify.howTo", { topic: s.topic, server: s.server })}</p>}

      <div className="space-y-2 border-t border-line pt-3">
        <Toggle label={t("notify.alarms")} checked={settings["notify.shift_alarms"]} onChange={(v) => setNow({ "notify.shift_alarms": v })} />
        <div className="flex flex-wrap items-center gap-3">
          <Toggle label={t("notify.tomorrow")} checked={settings["notify.tomorrow"]} onChange={(v) => setNow({ "notify.tomorrow": v })} />
          <input
            className="input w-auto"
            type="time"
            aria-label={t("notify.tomorrowTime")}
            value={settings["notify.tomorrow_time"]}
            onChange={(e) => e.target.value && setNow({ "notify.tomorrow_time": e.target.value })}
          />
        </div>
        <Toggle label={t("notify.offDays")} checked={settings["notify.tomorrow_off_days"]} onChange={(v) => setNow({ "notify.tomorrow_off_days": v })} />
        <Toggle label={t("notify.notes")} checked={settings["notify.note_reminders"]} onChange={(v) => setNow({ "notify.note_reminders": v })} />
      </div>

      {s && (
        <div className="space-y-1.5 border-t border-line pt-3 text-[12.5px]" data-testid="notify-status">
          <p className="text-text-dim">
            {s.last_sync ? t("notify.lastSync", { when: `${formatShortDate(s.last_sync, tz, lang)} ${formatTime(s.last_sync, tz, lang)}` }) : t("notify.neverSynced")}
          </p>
          <ErrorText>{s.last_error}</ErrorText>
          {s.upcoming.length > 0 && <p className="text-text-dim">{t("notify.upcoming")}</p>}
          <ul className="space-y-1">
            {s.upcoming.slice(0, 6).map((item) => (
              <li key={item.key} className="flex gap-2">
                <span className="w-28 shrink-0 text-text-dim">
                  {formatShortDate(item.fire_at, tz, lang)} {formatTime(item.fire_at, tz, lang)}
                </span>
                <span className={item.status === "failed" ? "text-hot" : ""}>{item.title}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Section>
  );
}
