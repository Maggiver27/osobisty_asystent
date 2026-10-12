import { useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bot,
  Camera,
  CheckCircle2,
  Cloud,
  Hourglass,
  ListChecks,
  MessageSquare,
  MessageSquarePlus,
  ScrollText,
  Send,
  Settings2,
  ShieldCheck,
  Trash2,
  WifiOff,
  XCircle,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";

import { ErrorText } from "../../components/Form";
import { Loading } from "../../components/States";
import {
  aiApi,
  useAiActions,
  useAiLog,
  useAiRun,
  useAiStatus,
  useConversation,
  useConversations,
  type AiAction,
  type AiLogEntry,
  type AiMessage,
  type AiStatus,
  type ConversationDetail,
} from "../../lib/ai";
import { api } from "../../lib/api";
import { formatTime, relativeDay } from "../../lib/format";
import { useLang, useT, type TranslationKey } from "../../lib/i18n";
import type { Settings } from "../../lib/types";
import { useNow } from "../../lib/useNow";
import { ActionCard } from "./ActionCard";
import { AiSettings } from "./AiSettings";
import { RotaPhoto } from "./RotaPhoto";

type Tab = "chat" | "approvals" | "log" | "photo" | "settings";
const TABS: { id: Tab; icon: LucideIcon }[] = [
  { id: "chat", icon: MessageSquare },
  { id: "approvals", icon: ListChecks },
  { id: "log", icon: ScrollText },
  { id: "photo", icon: Camera },
  { id: "settings", icon: Settings2 },
];

export function AssistantPage({ settings }: { settings: Settings }) {
  const t = useT();
  const tz = settings["location.timezone"];
  const [params, setParams] = useSearchParams();
  const tab = (TABS.some((x) => x.id === params.get("tab")) ? params.get("tab") : "chat") as Tab;
  const conversationId = params.get("c") ? Number(params.get("c")) : null;
  const status = useAiStatus();
  const pending = useAiActions("pending").data ?? [];

  function go(changes: Record<string, string | null>) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      for (const [key, value] of Object.entries(changes)) {
        if (value === null) next.delete(key);
        else next.set(key, value);
      }
      return next;
    });
  }

  return (
    <div className="flex min-h-[calc(100dvh-80px)] gap-4 px-4 pb-24 md:px-6 md:pb-6" data-testid="assistant-page">
      <aside className="hidden w-60 shrink-0 flex-col gap-3 lg:flex">
        <nav className="glass space-y-0.5 p-2" aria-label={t("ai.title")}>
          {TABS.map(({ id, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => go({ tab: id === "chat" ? null : id })}
              className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-[13.5px] ${tab === id ? "bg-accent/20 text-text" : "text-text-dim hover:bg-white/5"}`}
            >
              <Icon className="h-4 w-4" /> {t(`ai.tab.${id}`)}
              {id === "approvals" && pending.length > 0 && <span className="badge ml-auto">{pending.length}</span>}
            </button>
          ))}
        </nav>
        {tab === "chat" && <Conversations current={conversationId} tz={tz} onPick={(id) => go({ c: id === null ? null : String(id) })} />}
      </aside>

      <section className="flex min-w-0 flex-1 flex-col gap-3">
        <div className="flex gap-1.5 overflow-x-auto pb-1 lg:hidden" role="tablist">
          {TABS.map(({ id, icon: Icon }) => (
            <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => go({ tab: id === "chat" ? null : id })} className={`tab inline-flex shrink-0 items-center gap-1.5 border border-line ${tab === id ? "tab-active" : ""}`}>
              <Icon className="h-3.5 w-3.5" /> {t(`ai.tab.${id}`)}
              {id === "approvals" && pending.length > 0 && <span className="badge">{pending.length}</span>}
            </button>
          ))}
        </div>
        {tab === "chat" && <MobileConversations current={conversationId} onPick={(id) => go({ c: id === null ? null : String(id) })} />}
        {tab === "chat" && <ChatView settings={settings} status={status.data} conversationId={conversationId} onConversation={(id) => go({ c: id === null ? null : String(id) })} />}
        {tab === "approvals" && <ApprovalsView tz={tz} />}
        {tab === "log" && <LogView tz={tz} />}
        {tab === "photo" && <RotaPhoto settings={settings} />}
        {tab === "settings" && <AiSettings settings={settings} />}
      </section>
    </div>
  );
}

/** Na telefonie lista rozmów jako wybór nad czatem (na komputerze jest w kolumnie po lewej). */
function MobileConversations({ current, onPick }: { current: number | null; onPick: (id: number | null) => void }) {
  const t = useT();
  const list = useConversations().data ?? [];
  if (!list.length) return null;
  return (
    <select className="input lg:hidden" aria-label={t("ai.conversations")} value={current ?? ""} onChange={(e) => onPick(e.target.value ? Number(e.target.value) : null)}>
      <option value="">{t("ai.newChat")}</option>
      {list.map((c) => (
        <option key={c.id} value={c.id}>
          {c.title}
        </option>
      ))}
    </select>
  );
}

function Conversations({ current, tz, onPick }: { current: number | null; tz: string; onPick: (id: number | null) => void }) {
  const t = useT();
  const lang = useLang();
  const now = useNow(60_000);
  const list = useConversations().data ?? [];
  const { run } = useAiRun();
  return (
    <div className="glass flex min-h-0 flex-1 flex-col p-2">
      <button type="button" className="btn-primary mb-2 justify-center py-1.5 text-[13px]" onClick={() => onPick(null)}>
        <MessageSquarePlus className="h-4 w-4" /> {t("ai.newChat")}
      </button>
      <h2 className="card-title px-2 py-1">{t("ai.conversations")}</h2>
      {list.length === 0 && <p className="px-2 text-[12.5px] text-text-mute">{t("ai.noConversations")}</p>}
      <ul className="min-h-0 flex-1 space-y-0.5 overflow-y-auto" data-testid="ai-conversations">
        {list.map((c) => (
          <li key={c.id} className={`group flex items-center rounded-lg ${c.id === current ? "bg-accent/20" : "hover:bg-white/5"}`}>
            <button type="button" className="min-w-0 flex-1 px-2.5 py-1.5 text-left" onClick={() => onPick(c.id)}>
              <span className="block truncate text-[13px]">{c.title}</span>
              <span className="block text-[11px] text-text-mute">{relativeDay(c.updated_at, now, tz, lang, true)}</span>
            </button>
            <button
              type="button"
              className="icon-btn mr-1 opacity-0 group-hover:opacity-100 focus:opacity-100"
              aria-label={t("ai.deleteConversation")}
              onClick={async () => {
                if (!window.confirm(t("ai.deleteConfirm"))) return;
                await run(() => aiApi.deleteConversation(c.id));
                if (c.id === current) onPick(null);
              }}
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

const SUGGESTIONS: TranslationKey[] = ["ai.suggest.tomorrow", "ai.suggest.weekend", "ai.suggest.now", "ai.suggest.pay", "ai.suggest.plan", "ai.suggest.remind"];

function ChatView({ settings, status, conversationId, onConversation }: { settings: Settings; status?: AiStatus; conversationId: number | null; onConversation: (id: number | null) => void }) {
  const t = useT();
  const lang = useLang();
  const tz = settings["location.timezone"];
  const client = useQueryClient();
  const detail = useConversation(conversationId);
  const { run, pending, error, setError } = useAiRun();
  const [text, setText] = useState("");
  const [sending, setSending] = useState<string | null>(null);
  const [cloud, setCloud] = useState(false);
  const [params, setParams] = useSearchParams();
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const messages = detail.data?.messages ?? [];
  const actions = new Map((detail.data?.actions ?? []).map((a) => [a.id, a]));

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messages.length, sending]);

  async function send(message: string) {
    const value = message.trim();
    if (!value || pending) return;
    setSending(value);
    setText("");
    const reply = await run(() => aiApi.chat(value, conversationId, cloud));
    if (reply) {
      await client.fetchQuery({ queryKey: ["ai", "conversation", reply.conversation_id], queryFn: () => api<ConversationDetail>(`/api/ai/conversations/${reply.conversation_id}`) });
      if (reply.conversation_id !== conversationId) onConversation(reply.conversation_id);
      setCloud(false);
    } else {
      setText(value);
    }
    setSending(null);
    inputRef.current?.focus();
  }

  // Pytanie z palety poleceń albo z pulpitu: /asystent?q=…
  const asked = params.get("q");
  const handled = useRef<string | null>(null);
  useEffect(() => {
    if (!asked || handled.current === asked) return;
    handled.current = asked;
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.delete("q");
      next.delete("c");
      return next;
    });
    void send(asked);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [asked]);

  function submit(event: FormEvent) {
    event.preventDefault();
    void send(text);
  }

  const hybrid = settings["ai.mode"] === "hybrid" && status?.cloud_configured;
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3 xl:flex-row">
      <div className="glass flex min-h-[60dvh] min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-2 border-b border-line px-4 py-2.5">
          <Bot className="h-5 w-5 text-glow" />
          <h1 className="min-w-0 flex-1 truncate font-display text-[17px] tracking-wide">{detail.data?.title ?? t("ai.newChat")}</h1>
          <ModelBadge status={status} />
          {conversationId !== null && (
            <button type="button" className="btn-ghost px-2.5 py-1 text-[12px] lg:hidden" onClick={() => onConversation(null)}>
              <MessageSquarePlus className="h-3.5 w-3.5" /> {t("ai.newChat")}
            </button>
          )}
        </div>
        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-4" data-testid="ai-messages" aria-live="polite">
          {conversationId !== null && detail.isPending && <Loading />}
          {conversationId === null && !sending && (
            <div className="mx-auto max-w-xl py-6 text-center">
              <Bot className="mx-auto mb-3 h-10 w-10 text-glow" />
              <p className="text-[14.5px] leading-relaxed text-text-dim">{t("ai.welcome")}</p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {SUGGESTIONS.map((key) => (
                  <button key={key} type="button" className="chip border-line px-3 py-1.5 text-[12.5px] normal-case hover:border-line-strong" onClick={() => send(t(key))}>
                    {t(key)}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m) => (
            <Bubble key={m.id} message={m} actions={actions} tz={tz} lang={lang} />
          ))}
          {sending && (
            <>
              <Bubble message={{ id: -1, role: "user", content: sending, data: null, created_at: new Date().toISOString() }} actions={actions} tz={tz} lang={lang} />
              <p className="flex items-center gap-2 text-[13px] text-text-dim" data-testid="ai-thinking">
                <span className="h-2 w-2 animate-pulse rounded-full bg-glow" /> {t("ai.thinking")}
              </p>
            </>
          )}
          <div ref={endRef} />
        </div>
        <form onSubmit={submit} className="border-t border-line p-3">
          {status && !status.ollama && settings["ai.mode"] !== "cloud" && (
            <p className="mb-2 flex items-start gap-2 text-[12.5px] text-warm">
              <WifiOff className="mt-0.5 h-4 w-4 shrink-0" /> {t("ai.offline")}
            </p>
          )}
          {status?.ollama && status.models.length === 0 && <p className="mb-2 text-[12.5px] text-warm">{t("ai.noModels")}</p>}
          <div className="flex items-end gap-2">
            <textarea
              ref={inputRef}
              className="input min-h-[44px] flex-1 resize-none"
              rows={2}
              maxLength={4000}
              value={text}
              placeholder={t("ai.placeholder")}
              aria-label={t("ai.placeholder")}
              data-testid="ai-input"
              onChange={(e) => {
                setText(e.target.value);
                setError(null);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  void send(text);
                }
              }}
            />
            <button type="submit" className="btn-primary h-[44px] px-4" disabled={pending || !text.trim()} aria-label={t("ai.send")}>
              <Send className="h-4 w-4" />
            </button>
          </div>
          {hybrid && (
            <label className="mt-2 flex cursor-pointer items-center gap-2 text-[12.5px] text-text-dim" title={t("ai.cloudHint")}>
              <input type="checkbox" className="accent-[#2f80ed]" checked={cloud} onChange={(e) => setCloud(e.target.checked)} />
              <Cloud className="h-3.5 w-3.5" /> {t("ai.cloud")}
            </label>
          )}
          <ErrorText>{error}</ErrorText>
        </form>
      </div>
      <PendingPanel tz={tz} />
    </div>
  );
}

function ModelBadge({ status }: { status?: AiStatus }) {
  const t = useT();
  if (!status) return null;
  const local = status.ollama ? status.active_model : null;
  const label = status.mode === "cloud" && status.cloud_configured ? status.cloud_model : local;
  return (
    <span className={`chip shrink-0 normal-case ${label ? "border-line text-text-dim" : "border-warm/50 text-warm"}`} data-testid="ai-model">
      {label ? (
        <>
          <span className="h-1.5 w-1.5 rounded-full bg-ok" /> {label}
        </>
      ) : (
        <>
          <WifiOff className="h-3 w-3" /> {t("ai.set.disconnected")}
        </>
      )}
    </span>
  );
}

function Bubble({ message, actions, tz, lang }: { message: AiMessage; actions: Map<number, AiAction>; tz: string; lang: "pl" | "en" }) {
  const t = useT();
  const mine = message.role === "user";
  const data = message.data;
  const ids = data?.actions ?? [];
  return (
    <div className={`flex ${mine ? "justify-end" : "justify-start"}`} data-testid={mine ? "ai-user" : "ai-answer"}>
      <div className={`max-w-[88%] rounded-2xl px-4 py-2.5 text-[14px] leading-relaxed ${mine ? "border border-accent/40 bg-accent/20" : "border border-line bg-ink-850/50"} ${data?.error ? "border-warm/50" : ""}`}>
        <p className="whitespace-pre-wrap">{message.content}</p>
        {!mine && data?.tools && data.tools.length > 0 && (
          <div className="mt-1.5 flex flex-wrap gap-1" aria-label={t("ai.tools")}>
            {data.tools.map((tool, i) => (
              <span key={i} className={`chip normal-case ${tool.error || tool.denied ? "border-hot/50 text-hot" : "border-line text-text-mute"}`} title={tool.error ?? (tool.args ? JSON.stringify(tool.args) : undefined)}>
                {tool.tool}
                {tool.denied ? ` · ${t("ai.denied")}` : tool.error ? ` · ${t("ai.error")}` : ""}
              </span>
            ))}
          </div>
        )}
        {ids.map((id) => {
          const action = actions.get(id);
          return action ? <ActionCard key={id} action={action} tz={tz} /> : null;
        })}
        <div className="mt-1 flex flex-wrap gap-x-2 text-[10.5px] text-text-mute">
          <time>{formatTime(message.created_at, tz, lang)}</time>
          {!mine && data?.sources && data.sources.length > 0 && <span>{t("ai.sources", { list: data.sources.join(", ") })}</span>}
          {!mine && data?.model && <span>{t("ai.model", { name: data.model })}</span>}
        </div>
      </div>
    </div>
  );
}

function PendingPanel({ tz }: { tz: string }) {
  const t = useT();
  const pending = useAiActions("pending").data ?? [];
  if (!pending.length) return null;
  return (
    <aside className="glass max-h-[70dvh] overflow-y-auto p-3 xl:w-80 xl:shrink-0" data-testid="ai-pending">
      <h2 className="card-title mb-1 flex items-center gap-2">
        <Hourglass className="h-4 w-4 text-warm" /> {t("ai.tab.approvals")} ({pending.length})
      </h2>
      {pending.map((a) => (
        <ActionCard key={a.id} action={a} tz={tz} showReason />
      ))}
    </aside>
  );
}

function ApprovalsView({ tz }: { tz: string }) {
  const t = useT();
  const pending = useAiActions("pending");
  const all = useAiActions("").data ?? [];
  const decided = all.filter((a) => a.status !== "pending").slice(0, 30);
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <section className="glass p-4" data-testid="ai-approvals">
        <h1 className="card-title mb-2">{t("ai.tab.approvals")}</h1>
        {pending.isPending && <Loading />}
        {pending.data?.length === 0 && <p className="text-[13px] text-text-dim">{t("ai.noPending")}</p>}
        {pending.data?.map((a) => (
          <ActionCard key={a.id} action={a} tz={tz} showReason />
        ))}
      </section>
      <section className="glass p-4">
        <h2 className="card-title mb-2">{t("ai.recent")}</h2>
        {decided.map((a) => (
          <ActionCard key={a.id} action={a} tz={tz} showReason />
        ))}
      </section>
    </div>
  );
}

const LOG_ICON: Record<AiLogEntry["kind"], { icon: LucideIcon; color: string }> = {
  chat: { icon: MessageSquare, color: "text-glow" },
  proposal: { icon: Hourglass, color: "text-warm" },
  executed: { icon: CheckCircle2, color: "text-ok" },
  rejected: { icon: XCircle, color: "text-text-mute" },
  failed: { icon: AlertTriangle, color: "text-hot" },
  error: { icon: WifiOff, color: "text-hot" },
};

function LogView({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const now = useNow(60_000);
  const log = useAiLog(200);
  const [check, setCheck] = useState<{ ok: boolean; entries: number; broken_at?: number } | null>(null);
  return (
    <section className="glass p-4" data-testid="ai-log">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <h1 className="card-title flex-1">{t("ai.tab.log")}</h1>
        <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" onClick={async () => setCheck(await aiApi.verifyLog())}>
          <ShieldCheck className="h-4 w-4" /> {t("ai.log.verify")}
        </button>
      </div>
      <p className="mb-3 text-[12.5px] text-text-dim">{t("ai.log.note")}</p>
      {check && (
        <p className={`mb-3 text-[13px] ${check.ok ? "text-ok" : "text-hot"}`} role="status">
          {check.ok ? t("ai.log.ok", { n: check.entries }) : t("ai.log.broken", { id: check.broken_at ?? "?" })}
        </p>
      )}
      {log.isPending && <Loading />}
      {log.data?.length === 0 && <p className="text-[13px] text-text-dim">{t("ai.log.empty")}</p>}
      <ol className="space-y-2">
        {log.data?.map((entry) => {
          const { icon: Icon, color } = LOG_ICON[entry.kind] ?? LOG_ICON.chat;
          return (
            <li key={entry.id} className="flex items-start gap-3 rounded-lg border border-line px-3 py-2">
              <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${color}`} />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-baseline gap-x-2">
                  <span className="text-[11.5px] text-text-mute">{relativeDay(entry.at, now, tz, lang, true)}</span>
                  <span className={`text-[11.5px] ${color}`}>{t(`ai.log.${entry.kind}` as TranslationKey)}</span>
                </div>
                <p className="text-[13px] whitespace-pre-line">{entry.title}</p>
                {entry.detail && (
                  <details className="text-[12px] text-text-dim">
                    <summary className="cursor-pointer text-text-mute">…</summary>
                    <p className="whitespace-pre-wrap">{entry.detail}</p>
                  </details>
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
