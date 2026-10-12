import { LockKeyhole } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Logo } from "../components/Logo";
import { ApiError, api } from "../lib/api";
import { useT } from "../lib/i18n";

export function LoginPage({ firstRun, onDone }: { firstRun: boolean; onDone: () => void }) {
  const t = useT();
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (firstRun && password !== repeat) {
      setError(t("setup.mismatch"));
      return;
    }
    setBusy(true);
    try {
      await api(firstRun ? "/api/auth/setup" : "/api/auth/login", { method: "POST", json: { password } });
      onDone();
    } catch (e) {
      if (e instanceof ApiError && e.status === 429) setError(t("login.locked", { minutes: Math.ceil((e.retryAfter ?? 60) / 60) }));
      else if (e instanceof ApiError && e.status === 401) setError(t("login.wrong"));
      else setError(e instanceof Error ? e.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-full items-center justify-center p-4">
      <form onSubmit={submit} className="glass w-full max-w-[420px] space-y-4 p-7" data-testid="login-form">
        <Logo />
        <div className="flex items-center gap-2 pt-2">
          <LockKeyhole className="h-5 w-5 text-glow" />
          <h1 className="text-[19px] font-medium">{firstRun ? t("setup.title") : t("login.title")}</h1>
        </div>
        {firstRun && <p className="text-[13.5px] text-text-dim">{t("setup.intro")}</p>}
        <label className="block space-y-1.5">
          <span className="text-[12.5px] text-text-dim">{firstRun ? t("setup.password") : t("login.password")}</span>
          <input
            className="input"
            type="password"
            autoComplete={firstRun ? "new-password" : "current-password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoFocus
            required
            minLength={firstRun ? 8 : undefined}
            name="password"
          />
        </label>
        {firstRun && (
          <label className="block space-y-1.5">
            <span className="text-[12.5px] text-text-dim">{t("setup.repeat")}</span>
            <input className="input" type="password" autoComplete="new-password" value={repeat} onChange={(e) => setRepeat(e.target.value)} required name="repeat" />
          </label>
        )}
        {error && (
          <p className="text-[13px] text-hot" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="btn-primary w-full" disabled={busy}>
          {firstRun ? t("setup.submit") : t("login.submit")}
        </button>
      </form>
    </div>
  );
}
