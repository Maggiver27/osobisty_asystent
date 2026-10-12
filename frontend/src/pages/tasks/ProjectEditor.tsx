import { Archive, Plus, Trash2, X } from "lucide-react";
import { useState } from "react";

import { Choice, ErrorText, Field, Group, Toggle } from "../../components/Form";
import { Modal } from "../../components/Modal";
import { useT } from "../../lib/i18n";
import { projectPath, taskApi, useGoals, useTaskActions, type FieldDef, type Project, type Section, type StatusDef } from "../../lib/tasks";

const COLORS = ["#ef4444", "#f59e0b", "#22c55e", "#14b8a6", "#38bdf8", "#3b82f6", "#a78bfa", "#ec4899", "#94a3b8"];

function statusesToText(statuses: StatusDef[] | null, custom: boolean): string {
  return custom && statuses ? statuses.map((s) => `${s.name}${s.done ? " *" : ""}`).join("\n") : "";
}

function textToStatuses(text: string): StatusDef[] | null {
  const lines = text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);
  if (!lines.length) return null;
  return lines.map((line) => {
    const done = line.endsWith("*");
    const name = line.replace(/\*$/, "").trim();
    return { id: name.toLowerCase().replace(/[^a-z0-9ąćęłńóśźż]+/g, "-").replace(/[ąćęłńóśźż]/g, (c) => "acelnoszz"["ąćęłńóśźż".indexOf(c)]).slice(0, 30) || "status", name, done };
  });
}

export function ProjectEditor({
  project,
  kind = "project",
  parentId,
  projects,
  sections,
  onClose,
  onSaved,
}: {
  project?: Project;
  kind?: Project["kind"];
  parentId?: number | null;
  projects: Project[];
  sections: Section[];
  onClose: () => void;
  onSaved?: (p: Project) => void;
}) {
  const t = useT();
  const goals = useGoals().data ?? [];
  const actions = useTaskActions();
  const [name, setName] = useState(project?.name ?? "");
  const [type, setType] = useState<Project["kind"]>(project?.kind ?? kind);
  const [color, setColor] = useState(project?.color ?? COLORS[Math.floor(Math.random() * COLORS.length)]);
  const [parent, setParent] = useState<number | null>(project?.parent_id ?? parentId ?? null);
  const [description, setDescription] = useState(project?.description ?? "");
  const [start, setStart] = useState(project?.start_date ?? "");
  const [due, setDue] = useState(project?.due_date ?? "");
  const [goal, setGoal] = useState<number | null>(project?.goal_id ?? null);
  const [statuses, setStatuses] = useState(statusesToText(project?.statuses ?? null, project?.custom_statuses ?? false));
  const [fields, setFields] = useState<FieldDef[]>(project?.fields ?? []);
  const [caldav, setCaldav] = useState(project?.caldav ?? true);
  const [isPrivate, setPrivate] = useState(project?.private ?? false);
  const [section, setSection] = useState("");
  const own = project ? sections.filter((s) => s.project_id === project.id) : [];

  async function save() {
    const body: Partial<Project> = {
      name: name.trim(),
      kind: type,
      color,
      parent_id: parent,
      description,
      start_date: start || null,
      due_date: due || null,
      goal_id: goal,
      statuses: textToStatuses(statuses) as StatusDef[],
      fields,
      caldav,
      private: isPrivate,
    };
    const saved = await actions.run(() => taskApi.saveProject(body, project?.id));
    if (saved) {
      onSaved?.(saved);
      onClose();
    }
  }

  return (
    <Modal title={project ? t("t.project.edit") : t(type === "area" ? "t.newArea" : type === "list" ? "t.newList" : "t.newProject")} onClose={onClose} wide>
      <form
        className="space-y-4"
        data-testid="project-editor"
        onSubmit={(e) => {
          e.preventDefault();
          void save();
        }}
      >
        <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
          <Field label={t("t.project.name")}>
            <input className="input" value={name} autoFocus maxLength={120} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Group label=" ">
            <Choice value={type} onChange={setType} options={(["area", "project", "list"] as const).map((k) => ({ id: k, label: t(`t.kind.${k}`) }))} />
          </Group>
        </div>
        <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label={t("t.field.color")}>
          {COLORS.map((c) => (
            <button key={c} type="button" role="radio" aria-checked={color === c} aria-label={c} onClick={() => setColor(c)} className={`h-7 w-7 rounded-full ${color === c ? "ring-2 ring-white" : ""}`} style={{ background: c }} />
          ))}
          <input type="color" className="h-7 w-10 rounded" value={color} onChange={(e) => setColor(e.target.value)} aria-label={t("t.field.color")} />
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("t.project.parent")}>
            <select className="input" value={parent ?? ""} onChange={(e) => setParent(e.target.value ? Number(e.target.value) : null)}>
              <option value="">—</option>
              {projects
                .filter((p) => p.id !== project?.id)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {projectPath(projects, p.id)}
                  </option>
                ))}
            </select>
          </Field>
          <Field label={t("t.project.goal")}>
            <select className="input" value={goal ?? ""} onChange={(e) => setGoal(e.target.value ? Number(e.target.value) : null)}>
              <option value="">—</option>
              {goals.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
          </Field>
          {type === "project" && (
            <>
              <Field label={t("t.project.start")}>
                <input className="input" type="date" value={start} onChange={(e) => setStart(e.target.value)} />
              </Field>
              <Field label={t("t.project.due")}>
                <input className="input" type="date" value={due} onChange={(e) => setDue(e.target.value)} />
              </Field>
            </>
          )}
        </div>
        <Field label={t("t.field.notes")}>
          <textarea className="input min-h-[60px]" value={description} onChange={(e) => setDescription(e.target.value)} />
        </Field>
        {type !== "area" && (
          <Field label={t("t.project.statuses")} hint={t("t.project.statusesHint")}>
            <textarea className="input min-h-[80px] font-mono text-[12.5px]" value={statuses} placeholder={"Do zrobienia\nW toku\nTestowanie\nGotowe *"} onChange={(e) => setStatuses(e.target.value)} />
          </Field>
        )}
        {type === "project" && (
          <Group label={t("t.project.fields")}>
            <div className="space-y-1.5">
              {fields.map((f, i) => (
                <div key={f.id} className="flex flex-wrap items-center gap-1.5">
                  <input className="input w-44 py-1" placeholder={t("t.project.fieldName")} value={f.name} onChange={(e) => setFields(fields.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} />
                  <select className="input w-auto py-1" value={f.type} onChange={(e) => setFields(fields.map((x, j) => (j === i ? { ...x, type: e.target.value as FieldDef["type"] } : x)))} aria-label={t("t.project.fields")}>
                    {["text", "number", "money", "date", "select", "person", "link"].map((k) => (
                      <option key={k} value={k}>
                        {k}
                      </option>
                    ))}
                  </select>
                  {f.type === "select" && (
                    <input className="input w-48 py-1" placeholder="a, b, c" value={f.options.join(", ")} onChange={(e) => setFields(fields.map((x, j) => (j === i ? { ...x, options: e.target.value.split(",").map((o) => o.trim()).filter(Boolean) } : x)))} />
                  )}
                  <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => setFields(fields.filter((_, j) => j !== i))}>
                    <X className="h-4 w-4" />
                  </button>
                </div>
              ))}
              <button type="button" className="text-[12.5px] text-glow hover:underline" onClick={() => setFields([...fields, { id: Math.random().toString(36).slice(2, 10), name: "", type: "text", options: [] }])}>
                + {t("t.project.addField")}
              </button>
            </div>
          </Group>
        )}
        {project && (
          <Group label={t("t.project.sections")}>
            <div className="space-y-1">
              {own.map((s) => (
                <div key={s.id} className="flex items-center gap-2">
                  <input className="input py-1" defaultValue={s.name} aria-label={t("t.field.section")} onBlur={(e) => e.target.value.trim() && e.target.value !== s.name && actions.run(() => taskApi.saveSection(project.id, e.target.value.trim(), s.id))} />
                  <button type="button" className="icon-btn" aria-label={t("common.remove")} onClick={() => actions.run(() => taskApi.removeSection(s.id))}>
                    <X className="h-4 w-4" />
                  </button>
                </div>
              ))}
              <div className="flex gap-2">
                <input className="input py-1" placeholder={t("t.project.addSection")} value={section} onChange={(e) => setSection(e.target.value)} />
                <button type="button" className="btn-ghost px-3 py-1" disabled={!section.trim()} onClick={async () => (await actions.run(() => taskApi.saveSection(project.id, section.trim()))) && setSection("")}>
                  <Plus className="h-4 w-4" />
                </button>
              </div>
            </div>
          </Group>
        )}
        <div className="flex flex-wrap gap-4">
          <Toggle label={t("t.project.phone")} checked={caldav} onChange={setCaldav} />
          <Toggle label={t("t.field.private")} checked={isPrivate} onChange={setPrivate} />
        </div>
        <ErrorText>{actions.error}</ErrorText>
        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
          <button type="submit" className="btn-primary" disabled={!name.trim() || actions.pending}>
            {t("common.save")}
          </button>
          <button type="button" className="btn-ghost" onClick={onClose}>
            {t("common.cancel")}
          </button>
          {project && (
            <>
              <button type="button" className="btn-ghost" onClick={async () => (await actions.run(() => taskApi.saveProject({ status: project.status === "archived" ? "active" : "archived" }, project.id))) && onClose()}>
                <Archive className="h-4 w-4" /> {project.status === "archived" ? t("t.project.unarchive") : t("t.project.archive")}
              </button>
              <button
                type="button"
                className="btn-ghost ml-auto text-hot"
                onClick={async () => window.confirm(t("t.project.deleteConfirm", { name: project.name })) && (await actions.run(() => taskApi.removeProject(project.id))) !== undefined && onClose()}
              >
                <Trash2 className="h-4 w-4" /> {t("t.project.delete")}
              </button>
            </>
          )}
        </div>
      </form>
    </Modal>
  );
}
