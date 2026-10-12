import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

type Props = {
  title: string;
  icon: LucideIcon;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  testId?: string;
};

export function Card({ title, icon: Icon, actions, children, className = "", testId }: Props) {
  return (
    <section className={`glass glass-hover flex min-h-0 flex-col p-4 ${className}`} data-testid={testId}>
      <header className="mb-3 flex items-center gap-2.5">
        <Icon className="h-[18px] w-[18px] text-glow" strokeWidth={1.8} />
        <h2 className="card-title flex-1 truncate">{title}</h2>
        {actions}
      </header>
      <div className="flex min-h-0 flex-1 flex-col">{children}</div>
    </section>
  );
}

export function LinkAction({ label, onClick }: { label: string; onClick?: () => void }) {
  return (
    <button type="button" onClick={onClick} className="text-[12px] text-text-dim transition hover:text-text">
      {label} →
    </button>
  );
}
