import { useQueryClient } from "@tanstack/react-query";
import { CircleCheck, CircleX, KeyRound } from "lucide-react";
import { useEffect, useState } from "react";

import { Choice, ErrorText, Field, Group, Section, Toggle } from "../../components/Form";
import { CATEGORIES, useAiStatus, type AiCategory, type AiPermission } from "../../lib/ai";
import { useT, type TranslationKey } from "../../lib/i18n";
import { useUpdateSettings } from "../../lib/queries";
import type { Settings } from "../../lib/types";

const CLOUD_MODELS: { id: Settings["ai.cloud_model"]; label: string; price: string }[] = [
  { id: "claude-opus-5-5", label: "Claude Opus 5.5", price: "$4 / $20" },
  { id: "claude-sonnet-5-5", label: "Claude Sonnet 5.5", price: "$2 / $10" },
  { id: "claude-haiku-5-5", label: "Claude Haiku 5.5", price: "$0.10 / $0.50" },
];

function gigabytes(bytes: number | null) {
  return bytes ? `${(bytes / 1e9).toFixed(1)} GB` : "";
}

export function AiSettings({ settings: saved }: { settings: Settings }) {
  const t = useT();
  const client = useQueryClient();
  const update = useUpdateSettings();
  const status = useAiStatus();
  const [error, setError] = useState<string | null>(null);
  const [key, setKey] = useState("");
  // Wybór widać od razu; po błędzie zapisu wraca to, co jest na serwerze.
  const [settings, setDraft] = useState(saved);
  useEffect(() => setDraft(saved), [saved]);
  const save = (changes: Partial<Settings>) => {
    setDraft((d) => ({ ...d, ...changes }));
    return update.mutateAsync(changes).then(
      () => {
        setError(null);
        client.invalidateQueries({ queryKey: ["ai"] });
      },
      (e: Error) => {
        setError(e.message);
        setDraft(saved);
      },
    );
  };
  const s = status.data;
  const models = s?.models ?? [];
  const loaded = new Set((s?.loaded ?? []).map((m) => m.name));
  const permissions = settings["ai.permissions"];

  const modelSelect = (setting: "ai.model" | "ai.vision_model", label: TranslationKey) => (
    <Field label={t(label)}>
      <select className="input" value={settings[setting]} onChange={(e) => save({ [setting]: e.target.value } as Partial<Settings>)}>
        <option value="">{t("ai.set.auto")}</option>
        {settings[setting] && !models.some((m) => m.name === settings[setting]) && <option value={settings[setting]}>{settings[setting]}</option>}
        {models.map((m) => (
          <option key={m.name} value={m.name}>
            {m.name}
          </option>
        ))}
      </select>
    </Field>
  );

  return (
    <div className="grid items-start gap-4 xl:grid-cols-2" data-testid="ai-settings">
      <Section title={t("ai.set.status")}>
        <p className={`flex items-center gap-2 text-[13.5px] ${s?.ollama ? "text-ok" : "text-warm"}`} data-testid="ai-ollama">
          {s?.ollama ? <CircleCheck className="h-4 w-4" /> : <CircleX className="h-4 w-4" />}
          {s?.ollama ? t("ai.set.connected") : t("ai.set.disconnected")}
          {s?.active_model && <span className="text-text-dim">· {t("ai.set.active", { name: s.active_model })}</span>}
        </p>
        {s?.error && <p className="text-[12px] break-all text-text-mute">{s.error}</p>}
        {models.length > 0 && (
          <ul className="space-y-1 text-[13px]">
            {models.map((m) => (
              <li key={m.name} className="flex items-center gap-2 rounded-lg border border-line px-3 py-1.5">
                <span className="min-w-0 flex-1 truncate">{m.name}</span>
                <span className="text-[11.5px] text-text-mute">{[m.parameters, gigabytes(m.size)].filter(Boolean).join(" · ")}</span>
                {loaded.has(m.name) && <span className="chip border-ok/50 text-ok">{t("ai.set.loaded")}</span>}
              </li>
            ))}
          </ul>
        )}
        <p className="text-[12.5px] text-text-dim">{t("ai.set.help")}</p>
      </Section>

      <Section title={t("ai.set.mode")}>
        <Choice
          value={settings["ai.mode"]}
          options={(["local", "hybrid", "cloud"] as const).map((id) => ({ id, label: t(`settings.ai.${id}` as TranslationKey) }))}
          onChange={(v) => save({ "ai.mode": v })}
        />
        <div className="grid gap-3 sm:grid-cols-2">
          {modelSelect("ai.model", "ai.set.model")}
          {modelSelect("ai.vision_model", "ai.set.visionModel")}
        </div>
        <Group label={t("ai.set.protocol")}>
          <Choice
            value={settings["ai.protocol"]}
            options={(["auto", "native", "json"] as const).map((id) => ({ id, label: t(`ai.set.protocol.${id}`) }))}
            onChange={(v) => save({ "ai.protocol": v })}
          />
          <p className="text-[11.5px] text-text-mute">{t("ai.set.protocolHint")}</p>
        </Group>
        <Group label={t("ai.set.style")}>
          <Choice value={settings["ai.style"]} options={(["short", "detailed"] as const).map((id) => ({ id, label: t(`ai.set.style.${id}`) }))} onChange={(v) => save({ "ai.style": v })} />
        </Group>
        <Toggle label={t("ai.set.briefing")} checked={settings["ai.briefing_ai"]} onChange={(v) => save({ "ai.briefing_ai": v })} />
      </Section>

      <Section title={t("ai.set.permissions")} note={t("ai.set.permissionsNote")}>
        <table className="w-full text-[13px]" data-testid="ai-permissions">
          <thead>
            <tr className="text-left text-[11.5px] text-text-dim">
              <th className="py-1" />
              {(["off", "ask", "auto"] as const).map((p) => (
                <th key={p} className="px-1 py-1 text-center font-normal">
                  {t(`ai.perm.${p}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {CATEGORIES.map((category: AiCategory) => (
              <tr key={category} className="border-t border-line">
                <td className="py-1.5">{t(`ai.cat.${category}`)}</td>
                {(["off", "ask", "auto"] as AiPermission[]).map((p) => (
                  <td key={p} className="text-center">
                    {category === "delete" && p === "auto" ? (
                      <span className="text-text-mute">–</span>
                    ) : (
                      <input
                        type="radio"
                        className="accent-[#2f80ed]"
                        name={`perm-${category}`}
                        aria-label={`${t(`ai.cat.${category}`)}: ${t(`ai.perm.${p}`)}`}
                        checked={(permissions[category] ?? "ask") === p}
                        onChange={() => save({ "ai.permissions": { ...permissions, [category]: p } })}
                      />
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </Section>

      <Section title={t("ai.set.cloud")} note={t("ai.set.cloudNote")}>
        <Field label={t("ai.set.cloudKey")}>
          <div className="flex gap-2">
            <input
              className="input flex-1"
              type="password"
              autoComplete="off"
              value={key}
              placeholder={settings["ai.cloud_key"] ? t("ai.set.cloudKeySaved") : "sk-ant-…"}
              onChange={(e) => setKey(e.target.value)}
            />
            <button type="button" className="btn-primary px-3" disabled={!key.trim()} onClick={() => save({ "ai.cloud_key": key.trim() }).then(() => setKey(""))}>
              <KeyRound className="h-4 w-4" /> {t("common.save")}
            </button>
          </div>
        </Field>
        {settings["ai.cloud_key"] && (
          <button type="button" className="btn-ghost px-3 py-1 text-[12.5px]" onClick={() => save({ "ai.cloud_key": "" })}>
            {t("ai.set.removeKey")}
          </button>
        )}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("ai.set.cloudModel")} hint={t("ai.set.price")}>
            <select className="input" value={settings["ai.cloud_model"]} onChange={(e) => save({ "ai.cloud_model": e.target.value as Settings["ai.cloud_model"] })}>
              {CLOUD_MODELS.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label} ({m.price})
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("ai.set.limit")}>
            <input className="input" type="number" min={0} max={1000} defaultValue={settings["ai.cloud_limit_usd"]} onBlur={(e) => Number(e.target.value) !== settings["ai.cloud_limit_usd"] && save({ "ai.cloud_limit_usd": Number(e.target.value) })} />
          </Field>
        </div>
        {s && <p className="text-[12.5px] text-text-dim">{t("ai.set.cost", { day: s.cost_day_usd.toFixed(2), month: s.cost_month_usd.toFixed(2), limit: s.cost_limit_usd })}</p>}
      </Section>
      <ErrorText>{error}</ErrorText>
    </div>
  );
}
