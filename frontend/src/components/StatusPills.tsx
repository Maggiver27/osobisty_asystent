import { useState } from "react";

import { useT } from "../lib/i18n";
import { useHealth } from "../lib/queries";
import type { HealthCheck } from "../lib/types";

const DOT: Record<HealthCheck["status"] | "on" | "offline", string> = {
  on: "bg-glow shadow-[0_0_10px_2px_rgb(56_189_248/0.6)]",
  ok: "bg-ok",
  warn: "bg-warm",
  error: "bg-hot",
  off: "bg-text-mute",
  offline: "bg-hot",
};

export function StatusPills() {
  const t = useT();
  const health = useHealth();
  const [open, setOpen] = useState(false);
  const data = health.data;
  const offline = health.isError;
  const pills = [
    { label: t("status.local"), on: !offline && (data?.local ?? false) },
    { label: t("status.private"), on: !offline && (data?.private ?? false) },
    { label: t("status.ready"), on: !offline && (data?.ready ?? false) },
  ];
  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="glass flex items-center gap-1 rounded-xl px-2 py-1.5"
        aria-expanded={open}
        data-testid="status-pills"
      >
        {pills.map((pill, i) => (
          <span key={pill.label} title={pill.label} className={`flex items-center gap-2 px-1.5 py-0.5 sm:px-2.5 text-[12px] font-semibold uppercase tracking-wide ${i ? "border-l border-line" : ""}`}>
            <span className={`h-2.5 w-2.5 rounded-full ${pill.on ? DOT.on : offline ? DOT.offline : DOT.warn}`} />
            <span className={`hidden sm:inline ${pill.on ? "text-text" : "text-text-dim"}`}>{pill.label}</span>
          </span>
        ))}
      </button>
      {open && (
        <div className="glass absolute right-0 z-30 mt-2 w-[min(340px,calc(100vw-2rem))] p-4 text-sm" role="dialog">
          <h3 className="card-title mb-2">{t("status.title")}</h3>
          {offline ? (
            <p className="text-text-dim">{t("status.offline")}</p>
          ) : (
            <>
              <ul className="mb-3 space-y-1 text-[12.5px] text-text-dim">
                <li>• {t("status.local.yes")}</li>
                <li>• {data?.private ? t("status.private.yes") : t("status.private.no")}</li>
                <li>• {data?.ready ? t("status.ready.yes") : t("status.ready.no")}</li>
              </ul>
              <ul className="space-y-1.5">
                {data?.checks.map((check) => (
                  <li key={check.id} className="flex items-start gap-2 text-[12.5px]">
                    <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${DOT[check.status]}`} />
                    <span className="text-text-dim">{check.detail}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </div>
  );
}
