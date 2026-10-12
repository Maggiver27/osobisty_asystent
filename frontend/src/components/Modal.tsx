import { X } from "lucide-react";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";

/** Okno dialogowe: na komputerze na środku, na telefonie od dołu ekranu. Esc i kliknięcie obok zamykają. */
export function Modal({ title, onClose, children, wide = false }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const id = useId();
  const panel = useRef<HTMLDivElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  // Element, z którego otwarto okno (zapamiętany przed autoFocus pól w środku), dostaje fokus po zamknięciu.
  const [opener] = useState(() => document.activeElement as HTMLElement | null);

  // Tylko przy otwarciu: rodzic przekazuje zwykle nową funkcję onClose przy każdym renderze,
  // a ponowne ustawianie fokusu zabierałoby go z pola, w którym właśnie piszesz.
  useEffect(() => {
    if (!panel.current?.contains(document.activeElement)) panel.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && closeRef.current();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      opener?.focus?.();
    };
  }, []);

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-ink-950/60 backdrop-blur-sm sm:items-center sm:p-6" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div
        ref={panel}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby={id}
        className={`glass max-h-[92vh] w-full overflow-y-auto rounded-b-none p-5 outline-none sm:rounded-b-[14px] ${wide ? "sm:max-w-3xl" : "sm:max-w-lg"}`}
      >
        <header className="mb-4 flex items-start gap-3">
          <h2 id={id} className="flex-1 text-[17px] font-semibold">
            {title}
          </h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="×">
            <X className="h-4 w-4" />
          </button>
        </header>
        {children}
      </div>
    </div>
  );
}
