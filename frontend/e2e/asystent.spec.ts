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

// Backend rozmawia z udawaną Ollamą (e2e/fake_ollama.py): odpowiedzi są przewidywalne.
test("asystent: rozmowa, propozycja do zatwierdzenia, dziennik, uprawnienia, pulpit", async ({ page, isMobile }, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await enter(page);
  const suffix = info.project.name;

  // Mikrofon z mockupu prowadzi do rozmowy; model z Ollamy widać w nagłówku.
  await page.getByRole("button", { name: "Napisz do asystenta" }).click();
  await expect(page.getByTestId("assistant-page")).toBeVisible();
  await expect(page.getByTestId("ai-model")).toContainText("bielik:11b");
  await page.getByRole("button", { name: "Co zrobić teraz?" }).click();
  await expect(page.getByTestId("ai-answer").last()).toContainText("Odpowiedź testowa: Co zrobić teraz?");
  await expect(page).toHaveURL(/c=\d+/);

  // Polecenie działania: propozycja czeka na zatwierdzenie, zadania jeszcze nie ma.
  const input = page.getByTestId("ai-input");
  await input.fill(`dodaj zadanie Kupić mleko ${suffix}`);
  await input.press("Enter");
  const answer = page.getByTestId("ai-answer").last();
  await expect(answer).toContainText("czeka na Twoje zatwierdzenie");
  const action = answer.getByTestId("ai-action");
  await expect(action).toContainText(`Kupić mleko ${suffix}`);
  await expect(action.getByTestId("ai-action-status")).toHaveText("czeka na Ciebie");
  await action.getByRole("button", { name: "Zatwierdź" }).click();
  await expect(action.getByTestId("ai-action-status")).toHaveText("zrobione");
  const conversation = page.url();

  await page.goto("/zadania?v=nodate");
  await expect(page.getByTestId("task-row").filter({ hasText: `Kupić mleko ${suffix}` })).toBeVisible();

  // Odrzucenie z zakładki „Do zatwierdzenia”.
  await page.goto("/asystent");
  await input.fill(`dodaj zadanie Niepotrzebne ${suffix}`);
  await page.getByRole("button", { name: "Wyślij" }).click();
  await expect(page.getByTestId("ai-answer").last().getByTestId("ai-action")).toBeVisible();
  await page.goto("/asystent?tab=approvals");
  const waiting = page.getByTestId("ai-approvals").getByTestId("ai-action").filter({ hasText: `Niepotrzebne ${suffix}` });
  await expect(waiting).toContainText(`Na prośbę: „dodaj zadanie Niepotrzebne ${suffix}”`);
  await waiting.getByRole("button", { name: "Odrzuć" }).click();
  await expect(page.getByTestId("ai-approvals")).toContainText("Nic nie czeka na zatwierdzenie.");

  // Dziennik z łańcuchem skrótów.
  await page.goto("/asystent?tab=log");
  await expect(page.getByTestId("ai-log")).toContainText(`Kupić mleko ${suffix}`);
  await page.getByRole("button", { name: "Sprawdź spójność" }).click();
  await expect(page.getByRole("status")).toContainText("Dziennik nienaruszony");

  // Uprawnienia: zadania „Rób sam” → kolejne polecenie wykonuje się od razu; usuwanie nie ma opcji „Rób sam”.
  await page.goto("/asystent?tab=settings");
  await expect(page.getByTestId("ai-ollama")).toContainText("Ollama działa");
  await page.getByLabel("Zadania: Rób sam").check();
  await expect(page.getByLabel("Usuwanie: Rób sam")).toHaveCount(0);
  await page.goto("/asystent");
  await input.fill(`dodaj zadanie Od razu ${suffix}`);
  await input.press("Enter");
  await expect(page.getByTestId("ai-answer").last().getByTestId("ai-action-status")).toHaveText("zrobione");
  await page.goto("/asystent?tab=settings");
  await page.getByLabel("Zadania: Pytaj mnie").check();
  await expect(page.getByLabel("Zadania: Pytaj mnie")).toBeChecked();

  // Paleta poleceń: pytanie do asystenta z dowolnego miejsca.
  await page.goto("/");
  await expect(page.getByTestId("dashboard-grid")).toBeVisible();
  if (isMobile) await page.getByRole("button", { name: "Polecenia" }).click();
  else await page.keyboard.press("Control+k");
  await page.getByTestId("command-palette").getByRole("textbox").fill("jaka pogoda");
  await page.getByText("Zapytaj asystenta: „jaka pogoda”").click();
  await expect(page.getByTestId("ai-answer").last()).toContainText("Odpowiedź testowa: jaka pogoda");

  // Pulpit: aktywność z dziennika asystenta.
  await page.goto("/");
  await expect(page.getByTestId("card-activity")).toContainText(`Od razu ${suffix}`);
  const width = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  expect(width[0]).toBeLessThanOrEqual(width[1]);
  await page.goto(conversation);
  await expect(page.getByTestId("ai-conversations")).toContainText("Co zrobić teraz?");
  await expect(page.getByTestId("ai-answer").last()).toContainText("czeka na Twoje zatwierdzenie");
  await info.attach("asystent", { body: await page.screenshot(), contentType: "image/png" });
  await page.goto("/asystent?tab=settings");
  await expect(page.getByTestId("ai-ollama")).toContainText("Ollama działa");
  await info.attach("ustawienia AI", { body: await page.screenshot({ fullPage: true }), contentType: "image/png" });
  expect(errors).toEqual([]);
});
