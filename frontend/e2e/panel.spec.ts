import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "bardzo-tajne-haslo";

/** Pierwsze uruchomienie ustawia hasło; kolejne testy (i drugi projekt) się logują. */
async function enter(page: Page) {
  await page.goto("/");
  const form = page.getByTestId("login-form");
  await expect(form).toBeVisible();
  const repeat = page.locator('input[name="repeat"]');
  await page.fill('input[name="password"]', PASSWORD);
  if (await repeat.isVisible()) await repeat.fill(PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page.getByTestId("dashboard-grid")).toBeVisible();
}

function collectErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => {
    // Pogoda nie jest dostępna bez internetu (np. w CI) i to nie jest błąd panelu.
    if (m.type() === "error" && !m.text().includes("weather")) errors.push(m.text());
  });
  return errors;
}

test("pulpit jak na mockupie: karty, statusy, brak błędów", async ({ page }, info) => {
  const errors = collectErrors(page);
  await enter(page);
  for (const id of ["card-briefing", "card-agenda", "card-tasks", "card-inbox", "card-next-meeting", "card-commitments", "card-shifts", "card-planning", "card-activity"]) {
    await expect(page.getByTestId(id)).toBeVisible();
  }
  // Tekst z mockupu na pustej bazie, a gdy inne testy dodały już grafik – briefing z prawdziwego dnia.
  await expect(page.getByTestId("assistant-bubble")).toContainText(/Przygotowałem Twój dzień|Na dziś:|Jesteś na zmianie|Dziś zmiana|Wolne|Dzień po nockach/);
  await expect(page.getByTestId("clock")).toHaveText(/^\d{2}:\d{2}$/);
  await page.getByTestId("status-pills").click();
  await expect(page.getByRole("dialog")).toContainText("Serwer działa na Twoim komputerze");
  const width = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  expect(width[0]).toBeLessThanOrEqual(width[1]); // bez przewijania w poziomie
  await info.attach("pulpit", { body: await page.screenshot(), contentType: "image/png" });
  expect(errors).toEqual([]);
});

test("ustawienia: zmiana języka i cofnięcie z historii", async ({ page }) => {
  await enter(page);
  await page.goto("/ustawienia");
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Personal assistant" })).toBeVisible();
  await page.goto("/ustawienia");
  await page.getByRole("button", { name: "Undo" }).first().click();
  await expect(page.getByRole("heading", { name: "Ustawienia" })).toBeVisible();
});

test("wylogowanie i logowanie", async ({ page, isMobile }) => {
  await enter(page);
  if (isMobile) {
    await page.getByRole("link", { name: "Ustawienia" }).click();
    await page.getByRole("button", { name: "Wyloguj to urządzenie" }).click();
  } else {
    await page.getByRole("button", { name: "Wyloguj", exact: true }).click();
  }
  await expect(page.getByTestId("login-form")).toBeVisible();
  await page.fill('input[name="password"]', "zle-haslo");
  await page.locator('button[type="submit"]').click();
  await expect(page.getByRole("alert")).toHaveText("Nieprawidłowe hasło.");
  await page.fill('input[name="password"]', PASSWORD);
  await page.locator('button[type="submit"]').click();
  // Po zalogowaniu panel zostaje na stronie, z której się wylogowano.
  await expect(page.getByTestId("login-form")).toBeHidden();
  await expect(page.getByTestId("status-pills")).toBeVisible();
});
