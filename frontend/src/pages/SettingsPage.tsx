import { ArrowDown, ArrowUp, Eye, EyeOff, Undo2 } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";

import { api, ApiError } from "../lib/api";
import { formatShortDate, formatTime } from "../lib/format";
import { useLang, useT, type TranslationKey } from "../lib/i18n";
import { useHealth, useSessions, useSettingsHistory, useUndoSetting, useUpdateSettings } from "../lib/queries";
import type { Settings } from "../lib/types";

function Section({ title, children, note }: { title: string; children: ReactNode; note?: string }) {
  return (
    <section className="glass p-5">
      <h2 className="card-title mb-1">{title}</h2>
      {note && <p className="mb-3 text-[12.5px] text-text-dim">{note}</p>}
      <div className="mt-3 space-y-3">{children}</div>
    </section>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block space-y-1.5">
      <span className="text-[12.5px] text-text-dim">{label}</span>
      {children}
    </label>
  );
}

function Group({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="space-y-1.5">
      <span className="block text-[12.5px] text-text-dim">{label}</span>
      {children}
    </div>
  );
}

function Choice<T extends string>({ value, options, onChange }: { value: T; options: { id: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {options.map((o) => (
        <button key={o.id} type="button" onClick={() => onChange(o.id)} className={`tab border border-line ${value === o.id ? "tab-active" : ""}`}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function SettingsPage({ settings, onLogout }: { settings: Settings; onLogout: () => void }) {
  const t = useT();
  const lang = useLang();
  const tz = settings["location.timezone"];
  const update = useUpdateSettings();
  const [draft, setDraft] = useState(settings);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => setDraft(settings), [settings]);

  function set<K extends keyof Settings>(key: K, value: Settings[K]) {
    setDraft((d) => ({ ...d, [key]: value }));
    setSaved(false);
  }

  async function save(keys: (keyof Settings)[]) {
    setError(null);
    const changes = Object.fromEntries(keys.map((k) => [k, draft[k]]));
    try {
      await update.mutateAsync(changes);
      setSaved(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : t("common.error"));
    }
  }

  // Wygląd i karty zapisują się od razu; pola tekstowe przyciskiem „Zapisz”.
  function setNow<K extends keyof Settings>(key: K, value: Settings[K]) {
    set(key, value);
    update.mutate({ [key]: value } as Partial<Settings>);
  }

  const cards = draft["dashboard.cards"];
  function moveCard(index: number, delta: number) {
    const next = [...cards];
    const [card] = next.splice(index, 1);
    next.splice(index + delta, 0, card);
    setNow("dashboard.cards", next);
  }

  return (
    <div className="px-4 pb-24 md:px-6">
      <h1 className="mb-4 font-display text-[30px] font-light tracking-[0.12em] uppercase">{t("settings.title")}</h1>
      {error && <p className="mb-3 text-[13px] text-hot">{error}</p>}
      <div className="grid items-start gap-4 xl:grid-cols-2">
        <Section title={t("settings.profile")}>
          <Field label={t("settings.name")}>
            <input className="input" value={draft["profile.name"]} maxLength={60} onChange={(e) => set("profile.name", e.target.value)} />
          </Field>
          <SaveButton onClick={() => save(["profile.name"])} saved={saved} />
        </Section>

        <Section title={t("settings.appearance")}>
          <Group label={t("settings.language")}>
            <Choice
              value={draft["ui.language"]}
              options={[
                { id: "pl", label: "Polski" },
                { id: "en", label: "English" },
              ]}
              onChange={(v) => setNow("ui.language", v)}
            />
          </Group>
          <Group label={t("settings.wallpaper")}>
            <Choice
              value={draft["ui.wallpaper"]}
              options={(["sunset", "dawn", "night", "plain"] as const).map((id) => ({ id, label: t(`settings.wallpaper.${id}` as TranslationKey) }))}
              onChange={(v) => setNow("ui.wallpaper", v)}
            />
          </Group>
        </Section>

        <Section title={t("settings.location")}>
          <Field label={t("settings.locationName")}>
            <input className="input" value={draft["location.name"]} onChange={(e) => set("location.name", e.target.value)} />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label={t("settings.latitude")}>
              <input className="input" type="number" step="0.0001" value={draft["location.latitude"]} onChange={(e) => set("location.latitude", Number(e.target.value))} />
            </Field>
            <Field label={t("settings.longitude")}>
              <input className="input" type="number" step="0.0001" value={draft["location.longitude"]} onChange={(e) => set("location.longitude", Number(e.target.value))} />
            </Field>
          </div>
          <Field label={t("settings.timezone")}>
            <input className="input" value={draft["location.timezone"]} onChange={(e) => set("location.timezone", e.target.value)} />
          </Field>
          <SaveButton onClick={() => save(["location.name", "location.latitude", "location.longitude", "location.timezone"])} saved={saved} />
        </Section>

        <Section title={t("settings.ai")} note={t("settings.ai.note")}>
          <Choice
            value={draft["ai.mode"]}
            options={(["local", "hybrid", "cloud"] as const).map((id) => ({ id, label: t(`settings.ai.${id}` as TranslationKey) }))}
            onChange={(v) => setNow("ai.mode", v)}
          />
        </Section>

        <Section title={t("settings.dashboard")} note={t("settings.dashboard.note")}>
          <ul className="space-y-1.5">
            {cards.map((card, i) => (
              <li key={card.id} className="flex items-center gap-2 rounded-lg border border-line px-3 py-1.5">
                <span className={`flex-1 text-[13.5px] ${card.visible ? "" : "text-text-mute line-through"}`}>{t(`card.${card.id}` as TranslationKey)}</span>
                <button type="button" className="icon-btn" aria-label="up" disabled={i === 0} onClick={() => moveCard(i, -1)}>
                  <ArrowUp className="h-4 w-4" />
                </button>
                <button type="button" className="icon-btn" aria-label="down" disabled={i === cards.length - 1} onClick={() => moveCard(i, 1)}>
                  <ArrowDown className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  className="icon-btn"
                  aria-label="visible"
                  onClick={() => setNow("dashboard.cards", cards.map((c) => (c.id === card.id ? { ...c, visible: !c.visible } : c)))}
                >
                  {card.visible ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
                </button>
              </li>
            ))}
          </ul>
        </Section>

        <HistorySection tz={tz} lang={lang} />
        <SessionsSection tz={tz} lang={lang} onLogout={onLogout} />
        <PasswordSection />
        <SystemSection />
      </div>
    </div>
  );
}

function SaveButton({ onClick, saved }: { onClick: () => void; saved: boolean }) {
  const t = useT();
  return (
    <div className="flex items-center gap-3">
      <button type="button" className="btn-primary" onClick={onClick}>
        {t("common.save")}
      </button>
      {saved && <span className="text-[12.5px] text-ok">{t("common.saved")}</span>}
    </div>
  );
}

function short(value: unknown): string {
  const text = typeof value === "string" ? value : JSON.stringify(value);
  return text.length > 40 ? `${text.slice(0, 40)}…` : text;
}

function HistorySection({ tz, lang }: { tz: string; lang: "pl" | "en" }) {
  const t = useT();
  const history = useSettingsHistory();
  const undo = useUndoSetting();
  return (
    <Section title={t("settings.history")}>
      {history.data?.length === 0 && <p className="text-[13px] text-text-dim">{t("settings.history.empty")}</p>}
      <ul className="max-h-72 space-y-1 overflow-y-auto">
        {history.data?.map((change) => (
          <li key={change.id} className="flex items-center gap-2 text-[12.5px]">
            <span className="w-28 shrink-0 text-text-dim">
              {formatShortDate(change.changed_at, tz, lang)} {formatTime(change.changed_at, tz, lang)}
            </span>
            <span className="min-w-0 flex-1 truncate">
              <span className="text-text-dim">{change.key}:</span> {short(change.old_value)} → {short(change.new_value)}
            </span>
            <button type="button" className="icon-btn shrink-0" title={t("common.undo")} aria-label={t("common.undo")} onClick={() => undo.mutate(change.id)}>
              <Undo2 className="h-4 w-4" />
            </button>
          </li>
        ))}
      </ul>
    </Section>
  );
}

function SessionsSection({ tz, lang, onLogout }: { tz: string; lang: "pl" | "en"; onLogout: () => void }) {
  const t = useT();
  const sessions = useSessions();
  async function revoke(id: number) {
    await api(`/api/auth/sessions/${id}`, { method: "DELETE" });
    sessions.refetch();
  }
  return (
    <Section title={t("settings.sessions")}>
      <button type="button" className="btn-ghost" onClick={onLogout}>
        {t("settings.logoutHere")}
      </button>
      <ul className="space-y-1.5">
        {sessions.data?.map((s) => (
          <li key={s.id} className="flex items-center gap-2 text-[12.5px]">
            <span className="min-w-0 flex-1 truncate">
              {s.user_agent || "?"} <span className="text-text-dim">· {s.ip}</span>
              {s.current && <span className="ml-2 text-ok">({t("settings.sessions.current")})</span>}
            </span>
            <span className="shrink-0 text-text-dim">
              {formatShortDate(s.last_seen_at, tz, lang)} {formatTime(s.last_seen_at, tz, lang)}
            </span>
            {!s.current && (
              <button type="button" className="btn-ghost px-2 py-1 text-[12px]" onClick={() => revoke(s.id)}>
                {t("settings.sessions.logout")}
              </button>
            )}
          </li>
        ))}
      </ul>
    </Section>
  );
}

function PasswordSection() {
  const t = useT();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      await api("/api/auth/password", { method: "POST", json: { current_password: current, new_password: next } });
      setMessage({ ok: true, text: t("settings.password.changed") });
      setCurrent("");
      setNext("");
    } catch (e) {
      setMessage({ ok: false, text: e instanceof ApiError ? e.message : t("common.error") });
    }
  }
  return (
    <Section title={t("settings.password")}>
      <form onSubmit={submit} className="space-y-3">
        <Field label={t("settings.password.current")}>
          <input className="input" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required />
        </Field>
        <Field label={t("settings.password.new")}>
          <input className="input" type="password" autoComplete="new-password" minLength={8} value={next} onChange={(e) => setNext(e.target.value)} required />
        </Field>
        <button type="submit" className="btn-primary">
          {t("common.save")}
        </button>
        {message && <p className={`text-[12.5px] ${message.ok ? "text-ok" : "text-hot"}`}>{message.text}</p>}
      </form>
    </Section>
  );
}

function SystemSection() {
  const t = useT();
  const health = useHealth();
  return (
    <Section title={t("settings.system")}>
      <p className="text-[13px]">
        {t("settings.version")}: <span className="text-text-dim">{health.data?.version ?? "…"}</span>
      </p>
      <ul className="space-y-1 text-[12.5px] text-text-dim">
        {health.data?.checks.map((c) => (
          <li key={c.id}>
            {c.status === "ok" ? "✓" : c.status === "off" ? "–" : "!"} {c.detail}
          </li>
        ))}
      </ul>
      <a className="text-[13px] text-glow hover:underline" href="/api/docs" target="_blank" rel="noreferrer">
        {t("settings.apiDocs")} →
      </a>
    </Section>
  );
}
