import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "bardzo-tajne-haslo";

async function enter(page: Page) {
  await page.goto("/");
  await expect(page.getByTestId("login-form")).toBeVisible();
  const repeat = page.locator('input[name="repeat"]');
  await page.fill('input[name="password"]', PASSWORD);
  if (await repeat.isVisible()) await repeat.fill(PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page.getByTestId("dashboard-grid")).toBeVisible();
}

const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/London", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());

test("grafik: kreator, malowanie urlopu, notatka dnia, cofnięcie z historii", async ({ page }, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await enter(page);
  await page.goto("/grafik");

  // Pierwszy test tworzy grafik od zera; drugi projekt (telefon) dodaje kolejny przyciskiem „Nowy grafik”.
  const add = page.getByRole("button", { name: "Nowy grafik" });
  await expect(page.getByTestId("wizard").or(add)).toBeVisible();
  if (await add.isVisible()) await add.click();
  const name = `Grafik ${info.project.name}`;
  await page.getByLabel("Nazwa grafiku").fill(name);
  await page.getByRole("button", { name: "Dalej" }).click();
  await expect(page.getByTestId("type-D")).toBeVisible();
  await page.getByRole("button", { name: "Dalej" }).click();
  await page.getByRole("button", { name: "2 na 2" }).click();
  await expect(page.getByTestId("pattern-preview")).toContainText("D");
  await page.getByRole("button", { name: "Utwórz grafik" }).click();

  const cell = page.locator(`[data-testid="month-grid"] [data-day="${today}"]`);
  await expect(cell).toContainText("D"); // 2D 2O od dziś: dziś dzień
  await expect(page.getByRole("button", { name, pressed: true })).toBeVisible();

  await page.getByRole("button", { name: "Malowanie" }).click();
  await page.getByRole("toolbar").getByRole("button", { name: /Urlop/ }).click();
  await cell.click();
  await expect(cell).toContainText("U");
  await page.getByRole("button", { name: "Zakończ malowanie" }).click();

  await cell.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("Urlop");
  await dialog.getByLabel("Notatka dnia").fill("Odebrać paczkę");
  await dialog.getByRole("button", { name: "Zapisz", exact: true }).click();
  await expect(dialog.getByRole("button", { name: "Zapisano" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(cell).toHaveAttribute("aria-label", /Notatka dnia/);

  await page.getByRole("tab", { name: "Podsumowanie" }).click();
  await expect(page.getByTestId("stats")).toContainText("Dni urlopu");

  await page.getByRole("tab", { name: "Historia" }).click();
  const entry = page.getByTestId("shift-history").locator("li", { hasText: "Wyjątek U" }).first();
  await entry.getByRole("button", { name: "Cofnij" }).click();
  await expect(page.getByTestId("shift-history").locator("li", { hasText: "Cofnięto: Wyjątek U" }).first()).toBeVisible();
  await page.getByRole("tab", { name: "Miesiąc" }).click();
  await expect(cell).toContainText("D");

  const width = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  expect(width[0]).toBeLessThanOrEqual(width[1]);
  await info.attach("grafik", { body: await page.screenshot(), contentType: "image/png" });

  await page.goto("/");
  await expect(page.getByTestId("card-shifts")).not.toContainText("Nie masz jeszcze grafiku");
  expect(errors).toEqual([]);
});
