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

test("zadania: szybkie dodawanie, widoki, edycja, podzadania, tablica, nawyki, planer, pulpit", async ({ page, isMobile }, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await enter(page);
  const suffix = info.project.name;
  await page.goto("/zadania?v=upcoming");
  await expect(page.getByTestId("tasks-title")).toHaveText("Nadchodzące");

  // Szybkie dodawanie z podglądem rozpoznanych części (projekt powstaje sam).
  const quick = page.getByLabel("Szybkie dodawanie zadania");
  await quick.fill(`jutro 9 zadzwoń do Tomka ${suffix} p1 #Dom${suffix} @telefon 15min`);
  await expect(page.getByTestId("task-quick-preview")).toContainText("p1");
  await page.getByRole("button", { name: "Dodaj", exact: true }).click();
  const row = page.getByTestId("task-row").filter({ hasText: `zadzwoń do Tomka ${suffix}` });
  await expect(row).toBeVisible();
  await expect(row).toContainText("jutro 09:00");
  await expect(row).toContainText("@telefon");

  // Na dziś: dodanie i odhaczenie.
  await page.goto("/zadania?v=today");
  await quick.fill(`Kupić chleb ${suffix}`);
  await page.getByRole("button", { name: "Dodaj", exact: true }).click();
  const bread = page.getByTestId("task-row").filter({ hasText: `Kupić chleb ${suffix}` });
  await expect(bread).toBeVisible();
  await bread.getByRole("checkbox").click();
  await expect(bread).toBeHidden();

  // Edycja w szczegółach: tytuł, podzadanie, Mój dzień.
  await page.goto("/zadania?v=upcoming");
  await page.getByTestId("task-row").filter({ hasText: `zadzwoń do Tomka ${suffix}` }).click();
  const detail = page.getByTestId("task-detail");
  await expect(detail).toBeVisible();
  await detail.getByLabel("Tytuł").fill(`Zadzwonić do Tomka ${suffix}`);
  await detail.getByLabel("Dodaj podzadanie").fill("Przygotować pytania");
  await detail.getByLabel("Dodaj podzadanie").press("Enter");
  await expect(detail.getByRole("button", { name: "Przygotować pytania" })).toBeVisible();
  await detail.getByRole("button", { name: "Mój dzień" }).first().click();
  await detail.getByRole("button", { name: "Zapisz" }).click();
  await expect(detail).toBeHidden();
  await page.goto("/zadania?v=my_day");
  await expect(page.getByTestId("task-row").filter({ hasText: `Zadzwonić do Tomka ${suffix}` })).toBeVisible();

  // Projekt: tablica (przeciągnięcie do „W toku” na komputerze).
  await page.goto("/zadania?v=upcoming");
  if (isMobile) {
    await page.getByTestId("tasks-mobile-nav").getByRole("combobox").selectOption({ label: `Dom${suffix}` });
  } else {
    await page.getByTestId(`project-Dom${suffix}`).click();
  }
  await expect(page.getByTestId("tasks-title")).toContainText(`Dom${suffix}`);
  await page.getByRole("combobox", { name: "Widok" }).selectOption("board");
  const board = page.getByTestId("task-board");
  await expect(board).toBeVisible();
  if (!isMobile) {
    await board.getByTestId("task-row").filter({ hasText: `Zadzwonić do Tomka ${suffix}` }).dragTo(board.locator('[data-status="doing"]'));
    await expect(board.locator('[data-status="doing"]')).toContainText(`Zadzwonić do Tomka ${suffix}`);
  }
  await page.getByRole("combobox", { name: "Widok" }).selectOption("list");

  // Nawyk z odhaczeniem.
  await page.goto("/zadania?s=habits");
  await page.getByRole("button", { name: "Nowy nawyk" }).click();
  await page.getByLabel("Nawyk", { exact: true }).fill(`Spacer ${suffix}`);
  await page.getByRole("button", { name: "Zapisz" }).click();
  await page.getByRole("button", { name: `Zrobione dziś: Spacer ${suffix}` }).click();
  await expect(page.getByRole("button", { name: `Zrobione dziś: Spacer ${suffix}` })).toHaveAttribute("aria-pressed", "true");

  // Planer i przegląd tygodnia się otwierają.
  await page.goto("/zadania?s=planner");
  await expect(page.getByTestId("planner")).toBeVisible();
  await page.goto("/zadania?s=review");
  await expect(page.getByTestId("weekly-review")).toContainText("Skrzynka do uporządkowania");

  // Pulpit pokazuje prawdziwe zadania.
  await page.goto("/");
  await expect(page.getByTestId("dashboard-tasks")).toContainText(`Zadzwonić do Tomka ${suffix}`);

  const width = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  expect(width[0]).toBeLessThanOrEqual(width[1]);
  expect(errors).toEqual([]);
});
