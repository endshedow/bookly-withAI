import { test, expect } from "@playwright/test";

test("facts append new batches, preserve cards on errors, show exhaustion and restart", async ({ page }) => {
  let count = 0;
  await page.route("**/api/v1/facts/feed/**", async route => {
    count++;
    if (count === 3) return route.fulfill({ status: 503, json: { detail: "Test provider unavailable" } });
    const reset = route.request().url().includes("restart=1");
    const exhausted = count === 4;
    await route.fulfill({ json: { results: exhausted ? [] : Array.from({ length: 2 }, (_, n) => ({
      id: `${count}-${n}`, title: (reset ? "Повтор " : "Статья ") + `${count}-${n}`, summary: "Описание статьи из энциклопедии.",
      source: "https://ru.wikipedia.org/wiki/Test", online: true, fetched_at: "2026-12-03T00:00:00Z",
    })), exhausted, provider_unavailable: exhausted } });
  });
  await page.goto("/#/discover");
  await expect(page.locator(".fact-card h2")).toHaveText("Статья 1-0");
  await page.getByRole("button", { name: "Следующий факт" }).click();
  await page.getByRole("button", { name: "Загрузить ещё" }).click();
  await expect(page.locator(".fact-card h2")).toHaveText("Статья 2-0");
  await page.getByRole("button", { name: "Следующий факт" }).click();
  await page.getByRole("button", { name: "Загрузить ещё" }).click();
  await expect(page.getByRole("alert")).toHaveText("Test provider unavailable");
  await expect(page.locator(".fact-card h2")).toHaveText("Статья 2-1");
  await page.getByRole("button", { name: "Загрузить ещё" }).click();
  await page.getByRole("button", { name: "Начать заново с повторами" }).click();
  await expect(page.locator(".fact-card h2")).toHaveText("Повтор 5-0");
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await expect(page.locator(".fact-card a").first()).toHaveAttribute("rel", "noopener noreferrer");
});

test("quiz grades a round, displays source review and loads different questions", async ({ page }) => {
  await page.goto("/");
  await page.evaluate(async () => {
    const username = "quiz" + Date.now();
    await fetch("/api/v1/auth/register/", { method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": document.cookie.match(/csrftoken=([^;]+)/)![1] },
      body: JSON.stringify({ username, email: username + "@example.com", password: "test-password-123" }) });
  });
  await page.goto("/#/games");
  await page.reload();
  await expect(page.locator(".fact-options button").first()).toBeVisible();
  const first = await page.locator(".game-question h2").innerText();
  for (let n = 0; n < 5; n++) {
    await page.locator(".fact-options button").first().click();
    await page.getByRole("button", { name: "Далее", exact: true }).click();
  }
  await page.getByRole("button", { name: "Завершить тест" }).click();
  await expect(page.locator(".game-question details")).toHaveCount(5);
  await page.locator(".game-question summary").first().click();
  await expect(page.locator(".game-question details").first().getByRole("link", { name: "Источник" })).toBeVisible();
  await page.getByRole("button", { name: "Новый случайный тест" }).click();
  await expect(page.locator(".fact-options button").first()).toBeVisible();
  await expect(page.locator(".game-question h2")).not.toHaveText(first);
  await page.locator(".tools button").first().click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.locator(".game-question h2")).toContainText("What does this describe?");
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
