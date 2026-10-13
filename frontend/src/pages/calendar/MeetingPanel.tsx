import { useEffect, useState } from "react";

import { ErrorText, Field } from "../../components/Form";
import { calApi, useCalActions, type MeetingDecision, type MeetingNote } from "../../lib/calendar";
import { useT, type TranslationKey } from "../../lib/i18n";

const KINDS = ["decision", "task", "question"] as const;

export function MeetingPanel({ eventId }: { eventId: number }) {
  const t = useT();
  const actions = useCalActions();
  const [note, setNote] = useState<MeetingNote | null>(null);
  const [created, setCreated] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    void calApi.meeting(eventId).then((loaded) => {
      if (active) setNote(loaded);
    });
    return () => {
      active = false;
    };
  }, [eventId]);
  if (!note) return null;

  function update(patch: Partial<MeetingNote>) {
    setNote({ ...note!, ...patch });
  }

  async function save(next: MeetingNote = note!) {
    const saved = await actions.run(() => calApi.saveMeeting(eventId, next));
    if (saved) setNote(saved);
  }

  return (
    <section className="space-y-3 rounded-xl border border-line p-3" data-testid="meeting-panel">
      <h3 className="card-title">{t("cal.meet.title")}</h3>
      <div className="space-y-1.5">
        {note.agenda.map((point, index) => (
          <div key={index} className="flex gap-1.5">
            <input
              className="input min-w-0 flex-1"
              aria-label={t("cal.meet.point")}
              value={point.title}
              onChange={(e) => update({ agenda: note.agenda.map((item, i) => (i === index ? { ...item, title: e.target.value } : item)) })}
            />
            <input
              className="input w-20"
              type="number"
              min={0}
              aria-label="min"
              value={point.minutes ?? ""}
              onChange={(e) => update({ agenda: note.agenda.map((item, i) => (i === index ? { ...item, minutes: e.target.value === "" ? null : Number(e.target.value) } : item)) })}
            />
          </div>
        ))}
        <button type="button" className="btn-ghost px-2.5 py-1 text-[12px]" onClick={() => update({ agenda: [...note.agenda, { title: "", minutes: null }] })}>
          {t("cal.meet.addPoint")}
        </button>
      </div>
      <Field label={t("cal.meet.notes")}>
        <textarea className="input min-h-20" value={note.notes} onChange={(e) => update({ notes: e.target.value })} />
      </Field>
      <Field label={t("cal.meet.transcript")}>
        <textarea className="input min-h-20" value={note.transcript} onChange={(e) => update({ transcript: e.target.value })} />
      </Field>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn-ghost px-2.5 py-1 text-[12px]" onClick={() => void save()}>
          {t("common.save")}
        </button>
        <button
          type="button"
          className="btn-ghost px-2.5 py-1 text-[12px]"
          onClick={async () => {
            await save();
            const extracted = await actions.run(() => calApi.extractMeeting(eventId));
            if (extracted) setNote(extracted);
          }}
        >
          {t("cal.meet.extract")}
        </button>
        <button
          type="button"
          className="btn-primary px-2.5 py-1 text-[12px]"
          onClick={async () => {
            await save();
            const accepted = await actions.run(() => calApi.acceptMeeting(eventId));
            if (accepted) {
              setNote(accepted);
              setCreated(accepted.created_tasks);
            }
          }}
        >
          {t("cal.meet.accept")}
        </button>
      </div>
      {created != null && <p className="text-[12.5px] text-ok">{created}</p>}
      <ul className="space-y-1">
        {note.decisions.map((item, index) => (
          <li key={`${item.text}-${index}`} className="flex items-center gap-2 text-[13px]">
            <input
              type="checkbox"
              checked={item.accepted}
              onChange={(e) => update({ decisions: note.decisions.map((row, i) => (i === index ? { ...row, accepted: e.target.checked } : row)) })}
            />
            <select
              className="input w-auto py-1"
              value={item.kind}
              onChange={(e) => update({ decisions: note.decisions.map((row, i) => (i === index ? { ...row, kind: e.target.value as MeetingDecision["kind"] } : row)) })}
            >
              {KINDS.map((kind) => (
                <option key={kind} value={kind}>
                  {t(`cal.meet.${kind}` as TranslationKey)}
                </option>
              ))}
            </select>
            <span className="min-w-0 flex-1 truncate" title={item.quote}>
              {item.text}
              {item.task_id ? ` #${item.task_id}` : ""}
            </span>
          </li>
        ))}
      </ul>
      <ErrorText>{actions.error}</ErrorText>
    </section>
  );
}
