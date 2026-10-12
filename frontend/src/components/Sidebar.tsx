import {
  Bot,
  CalendarDays,
  CalendarRange,
  Handshake,
  Home,
  LogOut,
  Mail,
  NotebookPen,
  Settings,
  SquareCheckBig,
  UserRound,
  Users,
  type LucideIcon,
} from "lucide-react";
import { NavLink } from "react-router";

import { useT, type TranslationKey } from "../lib/i18n";

export const NAV: { to: string; icon: LucideIcon; label: TranslationKey }[] = [
  { to: "/", icon: Home, label: "nav.dashboard" },
  { to: "/grafik", icon: CalendarRange, label: "nav.shifts" },
  { to: "/kalendarz", icon: CalendarDays, label: "nav.calendar" },
  { to: "/zadania", icon: SquareCheckBig, label: "nav.tasks" },
  { to: "/poczta", icon: Mail, label: "nav.mail" },
  { to: "/zobowiazania", icon: Handshake, label: "nav.commitments" },
  { to: "/notatki", icon: NotebookPen, label: "nav.notes" },
  { to: "/kontakty", icon: Users, label: "nav.contacts" },
  { to: "/asystent", icon: Bot, label: "nav.assistant" },
];

export function Sidebar({ name, onLogout }: { name: string; onLogout: () => void }) {
  const t = useT();
  const item = ({ isActive }: { isActive: boolean }) =>
    `group relative flex h-12 w-full items-center justify-center rounded-xl transition ${
      isActive ? "bg-accent/25 text-text shadow-[inset_0_0_0_1px_rgb(80_170_255/0.45)]" : "text-text-dim hover:bg-white/5 hover:text-text"
    }`;
  return (
    <nav className="glass hidden w-[72px] shrink-0 flex-col items-center gap-1.5 rounded-none border-y-0 border-l-0 px-2 py-4 md:flex print:hidden" aria-label="menu">
      {NAV.map(({ to, icon: Icon, label }) => (
        <NavLink key={to} to={to} end={to === "/"} className={item} title={t(label)} aria-label={t(label)}>
          <Icon className="h-[22px] w-[22px]" strokeWidth={1.7} />
        </NavLink>
      ))}
      <div className="mt-auto flex w-full flex-col items-center gap-1.5">
        <NavLink to="/ustawienia" className={item} title={t("nav.settings")} aria-label={t("nav.settings")}>
          <Settings className="h-[22px] w-[22px]" strokeWidth={1.7} />
        </NavLink>
        <button type="button" onClick={onLogout} className={item({ isActive: false })} title={t("nav.logout")} aria-label={t("nav.logout")}>
          <LogOut className="h-[20px] w-[20px]" strokeWidth={1.7} />
        </button>
        <div className="mt-2 flex h-10 w-10 items-center justify-center rounded-full bg-accent text-[15px] font-semibold text-white shadow-[0_0_14px_rgb(47_128_237/0.6)]">
          {name ? name.charAt(0).toUpperCase() : <UserRound className="h-5 w-5" />}
        </div>
      </div>
    </nav>
  );
}

/** Dolny pasek na telefonie (zamiast paska bocznego). */
export function BottomNav() {
  const t = useT();
  const items = [...NAV.slice(0, 4), { to: "/ustawienia", icon: Settings, label: "nav.settings" as TranslationKey }];
  return (
    <nav className="glass fixed inset-x-0 bottom-0 z-20 flex justify-around rounded-none border-x-0 border-b-0 px-1 pt-1.5 pb-[max(env(safe-area-inset-bottom),6px)] md:hidden print:hidden">
      {items.map(({ to, icon: Icon, label }) => (
        <NavLink
          key={to}
          to={to}
          end={to === "/"}
          className={({ isActive }) => `flex flex-1 flex-col items-center gap-0.5 rounded-lg py-1 text-[10.5px] ${isActive ? "text-glow" : "text-text-dim"}`}
        >
          <Icon className="h-5 w-5" strokeWidth={1.7} />
          {t(label)}
        </NavLink>
      ))}
    </nav>
  );
}
