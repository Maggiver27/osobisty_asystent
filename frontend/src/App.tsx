import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { BrowserRouter, Route, Routes } from "react-router";

import { CommandPalette } from "./components/CommandPalette";
import { MicButton } from "./components/MicButton";
import { BottomNav, Sidebar } from "./components/Sidebar";
import { Loading } from "./components/States";
import { TopBar } from "./components/TopBar";
import { Wallpaper } from "./components/Wallpaper";
import { api, UNAUTHORIZED_EVENT } from "./lib/api";
import { LangProvider } from "./lib/i18n";
import { useAuthStatus, useSettings } from "./lib/queries";
import { CalendarPage } from "./pages/calendar/CalendarPage";
import { CalendarSettings } from "./pages/calendar/CalendarSettings";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { ModulePage } from "./pages/ModulePage";
import { SettingsPage } from "./pages/SettingsPage";
import { ShiftsPage } from "./pages/shifts/ShiftsPage";

function preferredLang() {
  return navigator.language?.toLowerCase().startsWith("pl") ? "pl" : "en";
}

export function App() {
  const client = useQueryClient();
  const auth = useAuthStatus();

  useEffect(() => {
    const onUnauthorized = () => client.invalidateQueries({ queryKey: ["auth"] });
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [client]);

  if (auth.isPending) {
    return (
      <>
        <Wallpaper variant="sunset" />
        <Loading />
      </>
    );
  }
  if (!auth.data?.authenticated) {
    return (
      <LangProvider lang={preferredLang()}>
        <Wallpaper variant="sunset" />
        <LoginPage firstRun={!auth.data?.configured} onDone={() => client.invalidateQueries()} />
      </LangProvider>
    );
  }
  return <AuthenticatedApp />;
}

function AuthenticatedApp() {
  const client = useQueryClient();
  const settings = useSettings();
  if (!settings.data) return <Loading />;
  const s = settings.data;

  async function logout() {
    await api("/api/auth/logout", { method: "POST" }).catch(() => undefined);
    // Najpierw ekran logowania, potem usunięcie danych poprzedniej sesji z pamięci.
    client.setQueryData(["auth"], { configured: true, authenticated: false });
    client.removeQueries({ predicate: (query) => query.queryKey[0] !== "auth" });
  }

  return (
    <LangProvider lang={s["ui.language"]}>
      <BrowserRouter>
        <Wallpaper variant={s["ui.wallpaper"]} />
        <div className="flex h-full">
          <Sidebar name={s["profile.name"]} onLogout={logout} />
          <div className="flex min-w-0 flex-1 flex-col overflow-y-auto">
            <TopBar tz={s["location.timezone"]} />
            <main className="flex-1 pt-2">
              <Routes>
                <Route index element={<DashboardPage settings={s} />} />
                <Route path="ustawienia" element={<SettingsPage settings={s} onLogout={logout} />} />
                <Route path="grafik" element={<ShiftsPage tz={s["location.timezone"]} />} />
                <Route path="kalendarz" element={<CalendarPage settings={s} />} />
                <Route path="kalendarz/ustawienia" element={<CalendarSettings settings={s} />} />
                <Route path="zadania" element={<ModulePage title="nav.tasks" stage="etap 4" description="Zadania i projekty: widoki, Gantt, automatyzacje, zadania w telefonie, import z Todoist." />} />
                <Route path="poczta" element={<ModulePage title="nav.mail" stage="etap 6" description="Jedna skrzynka dla Gmail, Outlook i innych kont; klasyfikacja, szkice i wysyłka po zatwierdzeniu." />} />
                <Route path="zobowiazania" element={<ModulePage title="nav.commitments" stage="etap 6" description="Moje zobowiązania, czekam na i follow-upy z cytatami źródeł." />} />
                <Route path="notatki" element={<ModulePage title="nav.notes" stage="etap 7" description="Notatki, dokumenty, OCR i wyszukiwanie po wszystkim." />} />
                <Route path="kontakty" element={<ModulePage title="nav.contacts" stage="etap 7" description="Jedna książka kontaktów z historią maili, spotkań i zobowiązań." />} />
                <Route path="asystent" element={<ModulePage title="nav.assistant" stage="etap 5" description="Rozmowa z lokalnym AI na Twojej Ollamie: polecenia, podgląd i zatwierdzanie." />} />
                <Route path="*" element={<DashboardPage settings={s} />} />
              </Routes>
            </main>
          </div>
        </div>
        <BottomNav />
        <MicButton />
        <CommandPalette tz={s["location.timezone"]} />
      </BrowserRouter>
    </LangProvider>
  );
}
