import { test, expect } from "@playwright/test";

test("switch layout at the reading position and restore a bookmark in either layout", async ({ page }) => {
  await page.goto("/");
  const id = await page.evaluate(async () => {
    const api = async (path: string, method = "GET", data?: object) => {
      const r = await fetch("/api/v1/" + path, {
        method, headers: { "Content-Type": "application/json", "X-CSRFToken": document.cookie.match(/csrftoken=([^;]+)/)![1] },
        body: data ? JSON.stringify(data) : undefined,
      });
      if (!r.ok) throw Error(await r.text());
      return r.json();
    };
    await fetch("/api/v1/auth/me/");
    const username = "reader" + Date.now();
    await api("auth/register/", "POST", { username, email: username + "@example.com", password: "test-reader-pass123" });
    await api("auth/me/", "PATCH", { is_author: true });
    const chapters = ["Первый день", "Через лес", "Вечер"].map((title) => ({
      title, html: Array.from({ length: 40 }, (_, i) => "<p>Параграф " + i + ". Тропа вела к дому.</p>").join(""),
    }));
    const book = await api("books/", "POST", { title: "Путевые заметки", language: "ru", chapters });
    await api("books/" + book.id + "/publish/", "POST");
    return book.id;
  });
  await page.goto("/#/read/" + id);
  await page.reload();
  const papers = page.locator(".chapter-page");
  const dropdown = page.getByLabel("Chapter", { exact: true });
  await expect(papers).toHaveCount(1);
  await page.getByRole("button", { name: "Сплошной текст" }).click();
  await expect(papers).toHaveCount(3);
  await papers.nth(1).locator("p").nth(12).evaluate(el => el.scrollIntoView({ block: "center" }));
  await expect(dropdown).toHaveValue("1");
  const top = await papers.nth(1).locator("p").nth(12).evaluate(el => el.getBoundingClientRect().top);
  await page.getByRole("button", { name: "По главам" }).click();
  await expect(papers).toHaveCount(1);
  await expect(papers.locator("h1")).toHaveText("Через лес");
  expect(Math.abs(await papers.locator("p").nth(12).evaluate(el => el.getBoundingClientRect().top) - top)).toBeLessThan(6);
  await expect.poll(async () => await page.evaluate(async (id) => {
    const b = await (await fetch("/api/v1/books/" + id + "/")).json();
    return b.state.progress?.chapter === b.chapters[1].id && b.state.progress?.within > 100;
  }, id)).toBe(true);
  await page.reload();
  await expect(papers.locator("h1")).toHaveText("Через лес");
  await expect.poll(async () => Math.abs(await papers.locator("p").nth(12).evaluate(el => el.getBoundingClientRect().top) - top)).toBeLessThan(6);
  page.once("dialog", dialog => dialog.accept("Моя закладка"));
  await page.getByLabel("Bookmark", { exact: true }).click();
  await expect(page.getByRole("button", { name: /Моя закладка/ })).toBeVisible();
  await page.getByRole("button", { name: "Сплошной текст" }).click();
  await dropdown.selectOption("2");
  await expect(dropdown).toHaveValue("2");
  await page.getByRole("button", { name: /Моя закладка/ }).click();
  await expect(dropdown).toHaveValue("1");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await expect(papers).toHaveCount(3);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("read an existing translation continuously and switch back to the original", async ({ page }) => {
  await page.goto("/#/books");
  await page.getByRole("heading", { name: "The Last Platform" }).click();
  const book = page.url();
  await page.getByRole("button", { name: "Переводы", exact: true }).click();
  await page.getByRole("link", { name: "Читать перевод" }).click();
  await expect(page.locator(".chapter-page h1")).toHaveText("Билет");
  await page.getByRole("button", { name: "Сплошной текст" }).click();
  await expect(page.locator(".chapter-page h1")).toHaveText(["Билет", "Поле"]);
  await expect(page.locator(".chapter-page").last()).toHaveAttribute("lang", "ru");
  await page.goto(book);
  await page.getByRole("link", { name: "Читать", exact: true }).click();
  await expect(page.locator(".chapter-page")).toHaveCount(2);
  await expect(page.locator(".chapter-page").first()).toHaveAttribute("lang", "en");
});

test("browser translation keeps chapter markup and can show the original again", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "Translator", { configurable: true, value: {
      availability: async () => "available",
      create: async () => ({ translate: async (text: string) => "Перевод " + text, destroy() {} }),
    } });
  });
  await page.goto("/#/books");
  await page.getByRole("heading", { name: "The Last Platform" }).click();
  await page.getByRole("link", { name: "Читать", exact: true }).click();
  const paper = page.locator(".chapter-page");
  const title = await paper.locator("h1").innerText();
  const paragraphs = await paper.locator("p").count();
  await page.getByRole("button", { name: /Перевести главу/ }).click();
  await expect(paper.locator("h1")).toHaveText("Перевод " + title);
  await expect(paper.locator("p")).toHaveCount(paragraphs);
  await expect(paper).toHaveAttribute("lang", "ru");
  await page.getByRole("button", { name: "Показать оригинал" }).click();
  await expect(paper.locator("h1")).toHaveText(title);
});
