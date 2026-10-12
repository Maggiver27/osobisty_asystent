import { Bot, CalendarPlus, CornerDownLeft, Search, Settings } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { useNavigate } from "react-router";

import { calApi, useCalActions, useSearch, type QuickPreview } from "../lib/calendar";
import { dayLabel } from "../lib/days";
import { dayKey } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import { Modal } from "./Modal";
import { NAV } from "./Sidebar";

export const PALETTE_EVENT = "asystent:palette";

type Item = { id: string; icon: ReactNode; label: string; detail?: string; run: () => void };

/** Ctrl+K (⌘K) z każdego miejsca: szybkie dodanie wydarzenia, pytanie do asystenta, szukanie w kalendarzu i przejście do modułu. */
export function CommandPalette({ tz }: { tz: string }) {
  const t = useT();
  const lang = useLang();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);
  const [preview, setPreview] = useState<QuickPreview | null>(null);
  const actions = useCalActions();
  const hits = useSearch(open ? text : "").data ?? [];

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((v) => !v);
      }
    };
    const onOpen = () => setOpen(true);
    window.addEventListener("keydown", onKey);
    window.addEventListener(PALETTE_EVENT, onOpen);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener(PALETTE_EVENT, onOpen);
    };
  }, []);

  useEffect(() => {
    if (!open) {
      setText("");
      setPreview(null);
      actions.setError(null);
    }
  }, [open]);

  const close = () => setOpen(false);
  const go = (to: string) => {
    close();
    navigate(to);
  };

  async function parse() {
    const result = await actions.run(() => calApi.quick(text));
    if (result) setPreview(result);
  }

  async function add() {
    if (!preview) return;
    const created = await actions.run(() => calApi.createEvent({ ...preview.event, tz }));
    if (created) go(`/kalendarz?data=${created.start.slice(0, 10)}`);
  }

  const query = text.trim().toLocaleLowerCase();
  const items: Item[] = [];
  // Pasujące moduły na górze (krótkie hasło jak „graf”), potem dodanie wydarzenia i wyniki wyszukiwania.
  for (const entry of [...NAV, { to: "/ustawienia", icon: Settings, label: "nav.settings" as const }, { to: "/kalendarz/ustawienia", icon: Settings, label: "cal.settings" as const }]) {
    const label = t(entry.label);
    if (query && !label.toLocaleLowerCase().includes(query)) continue;
    const Icon = entry.icon;
    items.push({ id: entry.to, icon: <Icon className="h-4 w-4 text-text-dim" />, label, detail: t("palette.go"), run: () => go(entry.to) });
  }
  if (query) {
    items.push({ id: "quick", icon: <CalendarPlus className="h-4 w-4 text-glow" />, label: t("palette.add", { text: text.trim() }), run: () => void parse() });
    items.push({ id: "ask", icon: <Bot className="h-4 w-4 text-glow" />, label: t("ai.palette.ask", { text: text.trim() }), run: () => go(`/asystent?q=${encodeURIComponent(text.trim())}`) });
  }
  for (const hit of hits.slice(0, 5)) {
    const when = hit.next ?? hit.start;
    const day = when.length === 10 ? when : hit.next ? dayKey(hit.next, tz) : when.slice(0, 10);
    items.push({
      id: `event-${hit.id}`,
      icon: <Search className="h-4 w-4 text-text-dim" />,
      label: hit.summary,
      detail: dayLabel(day, lang, { weekday: "short", day: "numeric", month: "short", year: "numeric" }),
      run: () => go(`/kalendarz?data=${day}`),
    });
  }
  const selected = Math.min(active, Math.max(0, items.length - 1));

  if (!open) return null;
  return (
    <Modal title={t("palette.title")} onClose={close}>
      <div data-testid="command-palette">
        <input
          className="input text-[15px]"
          autoFocus
          placeholder={t("palette.placeholder")}
          aria-label={t("palette.title")}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setActive(0);
            setPreview(null);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") setActive((selected + 1) % Math.max(1, items.length));
            else if (e.key === "ArrowUp") setActive((selected - 1 + items.length) % Math.max(1, items.length));
            else if (e.key === "Enter") preview ? void add() : items[selected]?.run();
            else return;
            e.preventDefault();
          }}
        />
        {preview && (
          <div className="mt-3 rounded-lg border border-glow/40 bg-accent/10 p-3 text-[13px]" data-testid="palette-preview">
            <div className="font-semibold">{preview.event.summary || t("cal.quick.noTitle")}</div>
            <div className="text-text-dim">
              {preview.event.all_day
                ? dayLabel(preview.event.start!, lang, { weekday: "long", day: "numeric", month: "long" })
                : `${dayLabel(preview.event.start!.slice(0, 10), lang, { weekday: "long", day: "numeric", month: "long" })}, ${preview.event.start!.slice(11, 16)}–${preview.event.end!.slice(11, 16)}`}
              {preview.event.rrule ? ` · ${t("cal.quick.repeats")}` : ""}
            </div>
            <button type="button" className="btn-primary mt-2 px-3 py-1.5 text-[12.5px]" disabled={!preview.event.summary || actions.pending} onClick={() => void add()}>
              <CornerDownLeft className="h-4 w-4" /> {t("common.add")}
            </button>
          </div>
        )}
        {actions.error && <p className="mt-2 text-[12.5px] text-hot">{actions.error}</p>}
        <ul className="mt-3 max-h-80 space-y-0.5 overflow-y-auto" role="listbox" aria-label={t("palette.title")}>
          {items.map((item, i) => (
            <li key={item.id} role="option" aria-selected={i === selected}>
              <button
                type="button"
                onMouseEnter={() => setActive(i)}
                onClick={item.run}
                className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-[13.5px] ${i === selected ? "bg-accent/20" : "hover:bg-white/5"}`}
              >
                {item.icon}
                <span className="min-w-0 flex-1 truncate">{item.label}</span>
                {item.detail && <span className="shrink-0 text-[12px] text-text-dim">{item.detail}</span>}
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-[11.5px] text-text-mute">{t("palette.hint")}</p>
      </div>
    </Modal>
  );
}
