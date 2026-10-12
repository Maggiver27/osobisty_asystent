import type { ReactNode } from "react";

export function Section({ title, children, note }: { title: string; children: ReactNode; note?: string }) {
  return (
    <section className="glass p-5">
      <h2 className="card-title mb-1">{title}</h2>
      {note && <p className="mb-3 text-[12.5px] text-text-dim">{note}</p>}
      <div className="mt-3 space-y-3">{children}</div>
    </section>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block space-y-1.5">
      <span className="text-[12.5px] text-text-dim">{label}</span>
      {children}
      {hint && <span className="block text-[11.5px] text-text-mute">{hint}</span>}
    </label>
  );
}

export function Group({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="space-y-1.5">
      <span className="block text-[12.5px] text-text-dim">{label}</span>
      {children}
    </div>
  );
}

export function Choice<T extends string>({ value, options, onChange }: { value: T; options: { id: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          aria-pressed={value === o.id}
          onClick={() => onChange(o.id)}
          className={`tab border border-line ${value === o.id ? "tab-active" : ""}`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Toggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-center gap-2.5 text-[13.5px]">
      <input type="checkbox" className="h-4 w-4 accent-[#2f80ed]" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      {label}
    </label>
  );
}

export function ErrorText({ children }: { children: ReactNode }) {
  if (!children) return null;
  return (
    <p role="alert" className="text-[13px] text-hot">
      {children}
    </p>
  );
}

/** Lista stref IANA do podpowiedzi (przeglądarka zna je wszystkie; starsze: tylko wpisywanie). */
export function TimezoneOptions({ id }: { id: string }) {
  const zones = typeof Intl.supportedValuesOf === "function" ? Intl.supportedValuesOf("timeZone") : [];
  return (
    <datalist id={id}>
      {zones.map((z) => (
        <option key={z} value={z} />
      ))}
    </datalist>
  );
}
