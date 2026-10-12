import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "bardzo-tajne-haslo";
const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/London" }).format(new Date());

async function enter(page: Page) {
  await page.goto("/");
  await expect(page.getByTestId("login-form")).toBeVisible();
  const repeat = page.locator('input[name="repeat"]');
  await page.fill('input[name="password"]', PASSWORD);
  if (await repeat.isVisible()) await repeat.fill(PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page.getByTestId("dashboard-grid")).toBeVisible();
}

test("kalendarz: szybkie dodawanie, edycja serii z wyborem zakresu, wyszukiwarka, widoki", async ({ page, isMobile }, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await enter(page);
  await page.goto("/kalendarz");
  const name = `Basen ${info.project.name}`;

  // Szybkie dodawanie: seria co tydzień od dziś.
  await page.getByLabel("Szybkie dodawanie").fill(`co tydzień 23:00 ${name} 30 min`);
  await page.getByRole("button", { name: "Sprawdź" }).click();
  const preview = page.getByTestId("quick-preview");
  await expect(preview).toContainText(name);
  await expect(preview).toContainText("powtarza się");
  await preview.getByRole("button", { name: "Dodaj" }).click();
  await expect(preview).toBeHidden();

  await page.getByRole("combobox", { name: "Widok" }).selectOption("agenda");
  const agenda = page.getByTestId("agenda");
  await expect(agenda.getByRole("button", { name: new RegExp(name) })).toHaveCount(5); // 30 dni = 5 wtorków… albo innych dni
  await agenda.getByRole("button", { name: new RegExp(name) }).nth(1).click();

  // Zmiana tylko jednego wystąpienia serii.
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByLabel("Tytuł")).toHaveValue(name);
  await dialog.getByLabel("Tytuł").fill(`${name} (zmienione)`);
  await dialog.getByRole("button", { name: "Zapisz" }).click();
  await page.getByTestId("scope-dialog").getByRole("button", { name: "Tylko to wydarzenie" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(agenda.getByRole("button", { name: new RegExp(`${name} \\(zmienione\\)`) })).toHaveCount(1);
  // Pozostałe 4 bez zmian (nazwa przycisku może mieć dopisek „Kolizja”, gdy seria z drugiego projektu testów jest o tej samej porze).
  await expect(agenda.getByRole("button", { name: new RegExp(`${name}(?! \\(zmienione\\))`) })).toHaveCount(4);

  // Wyszukiwarka znajduje serię (bez rozróżniania wielkości liter).
  await page.getByLabel("Szukaj w kalendarzu").fill(name.toUpperCase());
  await expect(page.getByTestId("search-results")).toContainText(name);
  await page.keyboard.press("Escape");

  // Nowe wydarzenie z formularza i widoki tygodnia / miesiąca.
  await page.getByRole("button", { name: "Nowe wydarzenie" }).click();
  await page.getByRole("dialog").getByLabel("Tytuł").fill(`Dentysta ${info.project.name}`);
  await page.getByRole("dialog").getByRole("button", { name: "Zapisz" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  // Na telefonie tydzień ma wąskie kolumny (dwa wydarzenia o tej samej porze nie mieszczą tekstu): sprawdzamy dzień.
  await page.getByRole("combobox", { name: "Widok" }).selectOption(isMobile ? "day" : "week");
  await expect(page.getByTestId("time-grid").getByText(`Dentysta ${info.project.name}`)).toBeVisible();
  await page.getByRole("combobox", { name: "Widok" }).selectOption("month");
  await expect(page.getByTestId("month-view").locator(`[data-day="${today}"]`)).toContainText(`Dentysta ${info.project.name}`);

  const width = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  expect(width[0]).toBeLessThanOrEqual(width[1]);
  await info.attach("kalendarz", { body: await page.screenshot(), contentType: "image/png" });
  expect(errors).toEqual([]);
});

test("kalendarz: ustawienia – nowy kalendarz, hasło dla telefonu, historia", async ({ page }, info) => {
  await enter(page);
  await page.goto("/kalendarz/ustawienia");
  const calendar = `Rodzina ${info.project.name}`;
  await page.getByLabel("Nowy kalendarz").fill(calendar);
  await page.getByRole("button", { name: "Dodaj" }).first().click();
  await expect(page.locator(`input[aria-label="Nazwa"][value="${calendar}"]`)).toBeVisible();
  await page.getByRole("button", { name: "Utwórz hasło aplikacji" }).click();
  await expect(page.getByTestId("app-password")).toContainText(/[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}/);
  await expect(page.getByTestId("calendar-history")).toContainText(`Nowy kalendarz: ${calendar}`);
});

test("kalendarz: skróty, N dni, pogoda, bufory, filtr kategorii, statystyki, link tylko zajętość", async ({ page, isMobile }, info) => {
  test.skip(isMobile, "skróty klawiszowe i panel boczny są na komputerze");
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await enter(page);
  const headers = { "X-Asystent": "1" };
  const category = await (await page.request.post("/api/calendar/categories", { headers, data: { name: "Zdrowie e2e", color: "#22c55e" } })).json();
  const title = `Fizjo ${info.project.name}`;
  const created = await page.request.post("/api/calendar/events", {
    headers,
    data: { summary: title, start: `${today}T10:00:00`, end: `${today}T11:00:00`, category_id: category.id, buffer_before: 30, location: "Klinika" },
  });
  expect(created.ok()).toBeTruthy();

  await page.goto("/kalendarz");
  const view = page.getByRole("combobox", { name: "Widok" });
  await expect(page.getByTestId("calendar-title")).toBeVisible();
  await page.keyboard.press("t");
  await page.keyboard.press("x");
  await expect(view).toHaveValue("3days");
  await page.getByLabel("Liczba dni").fill("5");
  await expect(view.locator("option:checked")).toHaveText("5 dni");
  await expect(page.getByTestId("time-grid").getByRole("button", { name: title })).toBeVisible();
  await expect(page.getByTestId("event-buffer").first()).toBeVisible();

  // Filtr kategorii chowa wydarzenie, „Pokaż wszystkie” przywraca.
  const filter = page.getByTestId("category-filter");
  await filter.getByLabel("Zdrowie e2e").uncheck();
  await expect(page.getByTestId("time-grid").getByRole("button", { name: title })).toBeHidden();
  await filter.getByRole("button", { name: "Pokaż wszystkie" }).click();
  await expect(page.getByTestId("time-grid").getByRole("button", { name: title })).toBeVisible();

  await page.keyboard.press("m");
  await expect(page.getByTestId("month-view")).toBeVisible();
  await page.keyboard.press("d");
  await expect(view).toHaveValue("day");
  await page.keyboard.press("/");
  await expect(page.getByLabel("Szukaj w kalendarzu")).toBeFocused();
  await page.getByLabel("Szukaj w kalendarzu").blur();

  // Statystyki czasu i eksport CSV dla zakresu widoku.
  await page.keyboard.press("s");
  const stats = page.getByTestId("stats-dialog");
  await expect(stats.getByTestId("stats-total")).toContainText("h");
  await expect(stats).toContainText("Zdrowie e2e");
  const csv = await page.request.get((await stats.getByRole("link", { name: "Eksport CSV" }).getAttribute("href"))!);
  expect(await csv.text()).toContain(title);
  await page.keyboard.press("Escape");
  await expect(stats).toBeHidden();

  // Link .ics w trybie „tylko zajętość” nie zdradza tytułu ani miejsca.
  const calendarId = (await (await page.request.get("/api/calendar/calendars")).json())[0].id;
  await page.goto("/kalendarz/ustawienia");
  const row = page.getByTestId(`calendar-${calendarId}`);
  await row.getByRole("button", { name: "Link tylko do odczytu" }).click();
  await row.getByRole("button", { name: "Tylko zajętość" }).click();
  await expect(row.getByRole("button", { name: "Tylko zajętość" })).toHaveAttribute("aria-pressed", "true");
  const link = await row.getByLabel("Link do kalendarza").inputValue();
  const feed = await (await page.request.get(link)).text();
  expect(feed).toContain("SUMMARY:Zajęty");
  expect(feed).not.toContain(title);
  expect(feed).not.toContain("Klinika");

  // Odliczanie widać na pulpicie.
  const inTenDays = new Date(Date.now() + 10 * 86_400_000).toISOString().slice(0, 10);
  await page.request.post("/api/calendar/events", { headers, data: { summary: "Urlop e2e", start: inTenDays, all_day: true, countdown: true } });
  await page.goto("/");
  await expect(page.getByTestId("countdowns")).toContainText(/Urlop e2e · za (9|10) dni/);
  expect(errors).toEqual([]);
});

test("paleta poleceń: Ctrl+K dodaje wydarzenie i przechodzi do modułu", async ({ page, isMobile }, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await enter(page);
  const open = async () => {
    if (isMobile) await page.getByRole("button", { name: "Polecenia" }).click();
    else await page.keyboard.press("Control+k");
    await expect(page.getByTestId("command-palette")).toBeVisible();
  };
  const title = `Paleta ${info.project.name}`;
  await open();
  await page.getByTestId("command-palette").getByRole("textbox").fill(`jutro 7:00 ${title}`);
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("palette-preview")).toContainText(title);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/kalendarz$/);
  await expect(page.getByTestId("time-grid").getByRole("button", { name: title })).toBeVisible();

  await open();
  await page.getByTestId("command-palette").getByRole("textbox").fill("graf");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/grafik$/);
  expect(errors).toEqual([]);
});
