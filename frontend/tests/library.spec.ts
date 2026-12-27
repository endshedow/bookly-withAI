import { test, expect } from "@playwright/test";
test("register, publish, read and play a shared recording", async ({
  page,
}) => {
  const name = "reader" + Date.now();
  await page.goto("/");
  await expect(page.locator(".card").first()).toBeVisible();
  await page.locator("a.account").click();
  await page.getByText("Создать аккаунт", { exact: true }).click();
  await page.locator("[name=username]").fill(name);
  await page.locator("[name=email]").fill(name + "@example.com");
  await page.locator("[name=password]").fill("demo-password-123");
  await page.getByRole("button", { name: "Зарегистрироваться" }).click();
  await expect(page.locator("a.account")).toContainText(name);
  await page.locator('aside a[href="#/studio"]').click();
  await page.getByRole("button", { name: "Стать автором" }).click();
  await page.getByRole("link", { name: "Создать", exact: true }).click();
  await page.getByLabel("Название", { exact: true }).fill("My book " + name);
  await page.locator(".tiptap").fill("A library beside the sea.");
  await page.getByRole("button", { name: "Опубликовать" }).click();
  await page.getByRole("link", { name: "Читать", exact: true }).click();
  await expect(page.getByText("A library beside the sea.")).toBeVisible();
  await page.locator('aside a[href="#/audio"]').click();
  await page.getByRole("heading", { name: "The Last Platform" }).click();
  await page
    .locator(".bookdetail")
    .getByRole("button", { name: "Слушать" })
    .click();
  await page
    .locator(".row")
    .getByRole("button", { name: "Слушать" })
    .first()
    .click();
  await expect(page.locator(".player")).toBeVisible();
  await expect
    .poll(() =>
      page
        .locator(".player audio")
        .first()
        .evaluate((el: HTMLAudioElement) => el.currentTime),
    )
    .toBeGreaterThan(0);
  await page.getByRole("button", { name: "Settings", exact: true }).click();
  await page.getByLabel("Atmosphere", { exact: true }).selectOption("rain");
  await expect
    .poll(() =>
      page
        .locator(".player audio")
        .last()
        .evaluate((el: HTMLAudioElement) => el.currentTime),
    )
    .toBeGreaterThan(0);
  await page.getByRole("button", { name: "Сменить тему" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.locator(".tools button").first().click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator('.bottom a[href="#/home"]').click();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
});

test("import a document, generate local speech, reuse it as a second reader", async ({
  browser,
  page,
}) => {
  const name = "author" + Date.now();
  await page.goto("/");
  const setup = await page.evaluate(async (name) => {
    const api = async (path: string, method = "GET", data?: any) => {
      const r = await fetch("/api/v1/" + path, {
        method,
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": document.cookie.match(/csrftoken=([^;]+)/)![1],
        },
        body: data ? JSON.stringify(data) : undefined,
      });
      if (!r.ok) throw Error(await r.text());
      return r.json();
    };
    await api("auth/register/", "POST", {
      username: name,
      email: name + "@example.com",
      password: "demo-password-123",
    });
    await api("auth/me/", "PATCH", { is_author: true });
    return api("books/", "POST", { title: "Imported " + name, language: "en",
      chapters: [{ title: "First", html: "<p>The sea is calm.</p>" }] });
  }, name);
  await page.goto("/#/edit/" + setup.id);
  await page.reload();
  await page.getByRole("button", { name: /Добавить главу/ }).click();
  const uploaded = page.waitForResponse(response => response.url().endsWith("/upload/") && response.ok());
  const reloaded = page.waitForEvent("domcontentloaded");
  await page.locator(".chapter-file input[type=file]").setInputFiles({
    name: "second.txt", mimeType: "text/plain", buffer: Buffer.from("The tide is rising."),
  });
  await uploaded;
  await reloaded;
  await expect(page.locator(".chapter-entry")).toHaveCount(2);
  await page.locator(".chapter-entry").last().click();
  await expect(page.locator(".tiptap")).toContainText("The tide is rising.");
  await page.locator(".chapter-entry").first().click();
  await expect(page.locator(".tiptap")).toContainText("The sea is calm.");
  await page.getByRole("button", { name: "Опубликовать" }).click();
  await page
    .locator(".bookdetail")
    .getByRole("button", { name: "Слушать" })
    .click();
  await page.getByLabel("Voice", { exact: true }).selectOption("local-en-rms");
  await page.getByRole("button", { name: "Создать аудиоверсию" }).click();
  await expect(
    page.locator(".row").getByRole("button", { name: "Слушать" }),
  ).toBeVisible({ timeout: 45000 });
  const guest = await browser.newContext();
  const reader = await guest.newPage();
  await reader.goto("http://127.0.0.1:8124/#/book/" + setup.id);
  await reader
    .locator(".bookdetail")
    .getByRole("button", { name: "Слушать" })
    .click();
  await reader.locator(".row").getByRole("button", { name: "Слушать" }).click();
  await expect
    .poll(() =>
      reader
        .locator(".player audio")
        .first()
        .evaluate((el: HTMLAudioElement) => el.currentTime),
    )
    .toBeGreaterThan(0);
  await guest.close();
});
