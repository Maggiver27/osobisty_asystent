import { Trash2 } from "lucide-react";
import { useState } from "react";

import { Choice, ErrorText, Field } from "../../components/Form";
import { Loading } from "../../components/States";
import { useT, type TranslationKey } from "../../lib/i18n";
import { libraryApi, useLibrary, useLibraryActions, type LibraryItem, type LibraryKind } from "../../lib/library";

const NOTES: LibraryKind[] = ["note", "document", "memory", "decision", "research", "learning", "agent"];
const PEOPLE: LibraryKind[] = ["contact", "shopping", "trip", "health", "home"];

const LABEL: Record<LibraryKind | "search", TranslationKey> = {
  note: "lib.notes",
  document: "lib.documents",
  memory: "lib.memory",
  decision: "lib.decisions",
  research: "lib.research",
  learning: "lib.learning",
  agent: "lib.agents",
  contact: "lib.contacts",
  shopping: "lib.shopping",
  trip: "lib.trips",
  health: "lib.health",
  home: "lib.home",
  search: "lib.search",
};

const TEXT: Partial<Record<LibraryKind, { key: string; label: TranslationKey }[]>> = {
  note: [
    { key: "folder", label: "lib.folder" },
    { key: "tags", label: "lib.tags" },
  ],
  decision: [{ key: "options", label: "lib.options" }],
  research: [{ key: "sources", label: "lib.sources" }],
  contact: [
    { key: "email", label: "lib.email" },
    { key: "phone", label: "lib.phone" },
    { key: "company", label: "lib.company" },
    { key: "birthday", label: "lib.birthday" },
  ],
  shopping: [{ key: "list", label: "lib.list" }],
  trip: [
    { key: "place", label: "lib.place" },
    { key: "start", label: "lib.from" },
    { key: "end", label: "lib.to" },
  ],
  health: [{ key: "when", label: "lib.when" }],
  home: [
    { key: "who", label: "lib.who" },
    { key: "next", label: "lib.next" },
  ],
};

function blankExtra(kind: LibraryKind): Record<string, string | boolean> {
  const extra: Record<string, string | boolean> = {};
  for (const field of TEXT[kind] ?? []) extra[field.key] = "";
  if (kind === "contact") extra.vip = false;
  if (kind === "shopping") extra.done = false;
  if (kind === "health") extra.kind = "visit";
  return extra;
}

export function LibraryPage({ group }: { group: "notes" | "people" }) {
  const t = useT();
  const kinds = group === "notes" ? NOTES : PEOPLE;
  const [tab, setTab] = useState<LibraryKind | "search">(kinds[0]);
  const title = group === "notes" ? t("nav.notes") : t("nav.contacts");
  return (
    <div className="space-y-3 px-4 pb-24 md:px-6" data-testid="library-page">
      <h1 className="font-display text-[30px] font-light tracking-[0.12em] uppercase">{title}</h1>
      <p className="max-w-3xl text-[13px] text-text-dim">{t("lib.assistant")}</p>
      <Choice
        value={tab}
        onChange={(value) => setTab(value as LibraryKind | "search")}
        options={[...kinds.map((id) => ({ id, label: t(LABEL[id]) })), ...(group === "notes" ? [{ id: "search" as const, label: t("lib.search") }] : [])]}
      />
      {tab === "agent" && <p className="text-[12.5px] text-text-dim">{t("lib.agentNote")}</p>}
      {tab === "search" ? <SearchBox /> : <KindBoard kind={tab} />}
    </div>
  );
}

function KindBoard({ kind }: { kind: LibraryKind }) {
  const t = useT();
  const list = useLibrary(kind);
  const actions = useLibraryActions();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [extra, setExtra] = useState<Record<string, string | boolean>>(() => blankExtra(kind));
  const [prevKind, setPrevKind] = useState(kind);
  if (kind !== prevKind) {
    setPrevKind(kind);
    setExtra(blankExtra(kind));
    setTitle("");
    setBody("");
  }
  if (list.isPending || !list.data) return <Loading />;

  async function add() {
    const saved = await actions.run(() => libraryApi.create({ kind, title: title.trim(), body, extra }));
    if (saved) {
      setTitle("");
      setBody("");
      setExtra(blankExtra(kind));
    }
  }

  return (
    <div className="space-y-3">
      <form
        className="glass space-y-3 p-3"
        onSubmit={(e) => {
          e.preventDefault();
          void add();
        }}
      >
        <Field label={t("lib.title")}>
          <input className="input" value={title} maxLength={300} onChange={(e) => setTitle(e.target.value)} required />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          {(TEXT[kind] ?? []).map((field) => (
            <Field key={field.key} label={t(field.label)}>
              <input className="input" value={String(extra[field.key] ?? "")} onChange={(e) => setExtra({ ...extra, [field.key]: e.target.value })} />
            </Field>
          ))}
        </div>
        {kind === "health" && (
          <Choice
            value={String(extra.kind ?? "visit")}
            onChange={(value) => setExtra({ ...extra, kind: value })}
            options={[
              { id: "visit", label: t("lib.visit") },
              { id: "med", label: t("lib.med") },
            ]}
          />
        )}
        {kind === "contact" && (
          <label className="flex items-center gap-2 text-[13px]">
            <input type="checkbox" checked={Boolean(extra.vip)} onChange={(e) => setExtra({ ...extra, vip: e.target.checked })} />
            {t("lib.vip")}
          </label>
        )}
        <Field label={t("lib.body")}>
          <textarea className="input min-h-20" value={body} onChange={(e) => setBody(e.target.value)} />
        </Field>
        <button type="submit" className="btn-primary px-3 py-1.5 text-[12.5px]" disabled={!title.trim()}>
          {t("lib.add")}
        </button>
        <ErrorText>{actions.error}</ErrorText>
      </form>
      {list.data.length === 0 && <p className="text-[13px] text-text-mute">{t("lib.empty")}</p>}
      <ul className="space-y-2">
        {list.data.map((item) => (
          <ItemRow key={item.id} item={item} />
        ))}
      </ul>
    </div>
  );
}

function ItemRow({ item }: { item: LibraryItem }) {
  const t = useT();
  const actions = useLibraryActions();
  const details = Object.entries(item.extra)
    .filter(([, value]) => value !== "" && value !== false)
    .map(([key, value]) => `${key}: ${value}`)
    .join(" · ");
  return (
    <li className="glass flex items-start gap-3 p-3" data-testid="library-item">
      {item.kind === "shopping" && (
        <input
          type="checkbox"
          className="mt-1"
          aria-label={t("lib.done")}
          checked={Boolean(item.extra.done)}
          onChange={(e) => void actions.run(() => libraryApi.update(item.id, { extra: { ...item.extra, done: e.target.checked } }))}
        />
      )}
      <div className="min-w-0 flex-1">
        <div className="truncate text-[14px] font-medium">{item.title}</div>
        {details && <div className="truncate text-[12px] text-text-dim">{details}</div>}
        {item.body && <p className="mt-1 whitespace-pre-wrap text-[13px] text-text-dim">{item.body}</p>}
      </div>
      <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => void actions.run(() => libraryApi.remove(item.id))}>
        <Trash2 className="h-4 w-4" />
      </button>
    </li>
  );
}

function SearchBox() {
  const t = useT();
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<{ id: number; title: string; snippet: string; source: string; kind: string }[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      className="space-y-3"
      onSubmit={async (e) => {
        e.preventDefault();
        setError(null);
        try {
          const data = await libraryApi.search(query);
          setHits(data.hits);
        } catch (err) {
          setHits(null);
          setError(err instanceof Error ? err.message : String(err));
        }
      }}
    >
      <Field label={t("lib.query")}>
        <input className="input" value={query} onChange={(e) => setQuery(e.target.value)} />
      </Field>
      <button type="submit" className="btn-primary px-3 py-1.5 text-[12.5px]">
        {t("lib.search")}
      </button>
      <ErrorText>{error}</ErrorText>
      {hits && hits.length === 0 && <p className="text-[13px] text-text-mute">{t("lib.noHits")}</p>}
      <ul className="space-y-2">
        {hits?.map((hit) => (
          <li key={`${hit.source}-${hit.kind}-${hit.id}`} className="glass p-3">
            <div className="text-[12px] text-text-dim">
              {hit.source} · {hit.kind}
            </div>
            <div className="text-[14px]">{hit.title}</div>
            {hit.snippet && <p className="truncate text-[13px] text-text-dim">{hit.snippet}</p>}
          </li>
        ))}
      </ul>
    </form>
  );
}
