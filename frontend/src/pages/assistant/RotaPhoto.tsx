import { Camera, Save } from "lucide-react";
import { useEffect, useState } from "react";

import { ErrorText, Field, Section } from "../../components/Form";
import { aiApi, imageToBase64, useAiRun, type RotaPreview, type RotaRow } from "../../lib/ai";
import { useLang, useT } from "../../lib/i18n";
import { useCalendars } from "../../lib/shifts";
import type { Settings } from "../../lib/types";

const OFF = "O";

type Row = RotaRow & { pick: boolean };

/** AI-08: zdjęcie grafiku → odczyt modelem → podgląd różnic → zapis zaznaczonych dni jako wyjątków. */
export function RotaPhoto({ settings }: { settings: Settings }) {
  const t = useT();
  const lang = useLang();
  const calendars = (useCalendars().data ?? []).filter((c) => c.owner === "me");
  const [calendarId, setCalendarId] = useState<number | null>(null);
  const calendar = calendars.find((c) => c.id === calendarId) ?? calendars[0];
  const [month, setMonth] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [preview, setPreview] = useState<RotaPreview | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [saved, setSaved] = useState<number | null>(null);
  const { run, pending, error } = useAiRun();

  useEffect(() => {
    if (!file) return;
    const next = URL.createObjectURL(file);
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [file]);

  const color = new Map((calendar?.types ?? []).map((x) => [x.code, x.color]));
  const codes = [...(calendar?.types ?? []).map((x) => x.code), OFF];

  async function read() {
    if (!file || !calendar) return;
    setSaved(null);
    const image = await imageToBase64(file);
    const out = await run(() => aiApi.rotaPhoto(calendar.id, image, month || null, settings["ai.mode"] === "cloud"));
    if (out) {
      setPreview(out);
      setRows(out.rows.map((r) => ({ ...r, pick: r.changed })));
    }
  }

  async function save() {
    if (!calendar) return;
    const picked = rows.filter((r) => r.pick).map(({ pick: _pick, ...r }) => ({ ...r, changed: true }));
    const out = await run(() => aiApi.rotaApply(calendar.id, picked));
    if (out) {
      setSaved(out.days);
      setPreview(null);
      setRows([]);
    }
  }

  const chip = (code: string) => (
    <span className="inline-flex min-w-7 justify-center rounded-md px-1.5 py-0.5 text-[12px] font-semibold" style={{ background: code === OFF ? "transparent" : `${color.get(code) ?? "#64748b"}33`, color: color.get(code) ?? "inherit" }}>
      {code === OFF ? t("ai.photo.off") : code}
    </span>
  );
  const picked = rows.filter((r) => r.pick).length;

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,420px)_1fr]" data-testid="ai-photo">
      <Section title={t("ai.tab.photo")} note={t("ai.photo.note")}>
        {calendars.length === 0 ? (
          <p className="text-[13px] text-warm">{t("ai.photo.noCalendar")}</p>
        ) : (
          <>
            <Field label={t("ai.photo.calendar")}>
              <select className="input" value={calendar?.id} onChange={(e) => setCalendarId(Number(e.target.value))}>
                {calendars.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field label={t("ai.photo.month")}>
              <input className="input" type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
            </Field>
            <Field label={t("ai.photo.file")}>
              <input className="input" type="file" accept="image/*" capture="environment" data-testid="ai-photo-file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            </Field>
            {url && <img src={url} alt="" className="max-h-64 w-full rounded-lg border border-line object-contain" />}
            <button type="button" className="btn-primary" disabled={!file || pending} onClick={read}>
              <Camera className="h-4 w-4" /> {pending && !preview ? t("ai.photo.reading") : t("ai.photo.read")}
            </button>
          </>
        )}
        {saved !== null && (
          <p className="text-[13px] text-ok" role="status">
            {t("ai.photo.saved", { n: saved })}
          </p>
        )}
        <ErrorText>{error}</ErrorText>
      </Section>

      {preview && (
        <section className="glass p-4" data-testid="ai-photo-preview">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <h2 className="card-title flex-1">{t("ai.model", { name: preview.model })}</h2>
            <button type="button" className="btn-primary px-3 py-1.5 text-[13px]" disabled={!picked || pending} onClick={save}>
              <Save className="h-4 w-4" /> {t("ai.photo.save", { n: picked })}
            </button>
          </div>
          {preview.note && <p className="mb-2 text-[12.5px] text-warm">{preview.note}</p>}
          <div className="overflow-x-auto">
            <table className="w-full text-[13px]">
              <thead className="text-left text-[11.5px] text-text-dim">
                <tr>
                  <th className="py-1 pr-2" />
                  <th className="py-1 pr-2">{t("ai.photo.day")}</th>
                  <th className="py-1 pr-2">{t("ai.photo.current")}</th>
                  <th className="py-1">{t("ai.photo.new")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row, i) => (
                  <tr key={row.day} className={`border-t border-line ${row.changed ? "" : "text-text-mute"}`}>
                    <td className="py-1 pr-2">
                      <input type="checkbox" className="accent-[#2f80ed]" checked={row.pick} aria-label={row.day} onChange={(e) => setRows(rows.map((r, j) => (j === i ? { ...r, pick: e.target.checked } : r)))} />
                    </td>
                    <td className="py-1 pr-2 whitespace-nowrap">{new Intl.DateTimeFormat(lang === "pl" ? "pl-PL" : "en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${row.day}T12:00:00Z`))}</td>
                    <td className="py-1 pr-2">{chip(row.current)}</td>
                    <td className="py-1">
                      <select
                        className="input w-auto py-0.5 text-[12.5px]"
                        value={row.code}
                        aria-label={`${row.day} ${t("ai.photo.new")}`}
                        onChange={(e) => setRows(rows.map((r, j) => (j === i ? { ...r, code: e.target.value, pick: true, changed: e.target.value !== r.current } : r)))}
                      >
                        {codes.map((code) => (
                          <option key={code} value={code}>
                            {code === OFF ? t("ai.photo.off") : code}
                          </option>
                        ))}
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {preview.problems.length > 0 && (
            <div className="mt-3 text-[12.5px] text-warm">
              <p className="font-medium">{t("ai.photo.problems")}:</p>
              <ul className="list-inside list-disc">
                {preview.problems.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
