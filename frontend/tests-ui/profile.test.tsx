import React, { act } from "react";
import { createRoot, Root } from "react-dom/client";
import { beforeEach, afterEach, describe, it, expect, vi } from "vitest";
import Profile from "../src/profile";
import Games from "../src/games";
import { C } from "../src/core";

const mocks = vi.hoisted(() => ({ api: vi.fn(), go: vi.fn(), data: null as any, game: null as any }));
vi.mock("../src/core", async importOriginal => {
  const original = await importOriginal<any>();
  return { ...original, api: mocks.api, go: mocks.go,
    useLoad: (path: string) => ({ data: path.startsWith("games/") ? mocks.game : mocks.data, error: "" }) };
});
let host: HTMLDivElement, root: Root, ctx: any;
const user = { id: "reader-1", username: "Simple", email: "reader@example.com", bio: "Люблю фантастику", verified: true, is_author: true,
  date_joined:"2026-12-01T00:00:00Z", preferences:{personal:true}, stats:{level:8, books:4, perfect_quizzes:3, favorites:6, reading:2, publications:1} };
function button(name: string) { return Array.from(host.querySelectorAll("button")).find(b => b.textContent === name)!; }
async function show(node: React.ReactNode) { await act(async () => root.render(<C.Provider value={ctx}>{node}</C.Provider>)); }
beforeEach(() => {
  (globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
  mocks.api.mockReset(); mocks.go.mockReset(); mocks.data = structuredClone(user);
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
  ctx = { t:(ru:string,en:string)=>ru,lang:"ru",user:structuredClone(user),U:vi.fn(),N:vi.fn(),need:vi.fn() };
});
afterEach(async () => { await act(async()=>root.unmount()); host.remove(); });

describe("reader profile", () => {
  it("shows private stats, identity and useful links without creating a quiz", async () => {
    await show(<Profile/>);
    expect(host.querySelector("h1")?.textContent).toBe("Мой профиль");
    expect(host.querySelector(".profile-level strong")?.textContent).toBe("8");
    expect(Array.from(host.querySelectorAll(".profile-stats strong")).map(n=>n.textContent)).toEqual(["4","3","6"]);
    expect(host.textContent).toContain("reader@example.com");
    expect(host.querySelector('a[href="#/audio"]')).not.toBeNull();
    expect(mocks.api).not.toHaveBeenCalled();
  });
  it("saves bio and preference without losing stats", async () => {
    await show(<Profile/>);
    const field=host.querySelector("textarea")!;
    await act(async()=> {
      const set=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,"value")!.set!;
      set.call(field,"Читаю новую книгу"); field.dispatchEvent(new Event("input",{bubbles:true}));
      host.querySelector<HTMLInputElement>('input[name="personal"]')!.click();
    });
    mocks.api.mockResolvedValue({...user,bio:"Читаю новую книгу",preferences:{personal:false}});
    await act(async()=>host.querySelector("form")!.dispatchEvent(new Event("submit",{bubbles:true,cancelable:true})));
    expect(mocks.api).toHaveBeenCalledWith("auth/me/","PATCH",{bio:"Читаю новую книгу",preferences:{personal:false}});
    expect(ctx.U).toHaveBeenCalled();
    expect(host.textContent).toContain("Изменения сохранены");
  });
  it("keeps the profile and reports a failed save", async () => {
    await show(<Profile/>); mocks.api.mockRejectedValue(new Error("Сохранение недоступно"));
    await act(async()=>host.querySelector("form")!.dispatchEvent(new Event("submit",{bubbles:true,cancelable:true})));
    expect(host.querySelector('[role="alert"]')?.textContent).toBe("Сохранение недоступно");
    expect(button("Сохранить изменения").disabled).toBe(false);
    expect(ctx.U).not.toHaveBeenCalled();
  });
  it("has English labels and signs out", async () => {
    ctx.t=(_:string,en:string)=>en;ctx.lang="en";
    await show(<Profile/>);
    expect(host.querySelector("h1")?.textContent).toBe("My profile");
    mocks.api.mockResolvedValue({});
    await act(async()=>button("Sign out").click());
    expect(mocks.api).toHaveBeenCalledWith("auth/logout/","POST");
    expect(ctx.U).toHaveBeenCalledWith(null);
    expect(mocks.go).toHaveBeenCalledWith("home");
  });
  it("mini games link to profile instead of displaying profile counters", async () => {
    mocks.game={token:"token",level:8,books:4,perfect_quizzes:3,questions:[{id:"q1",question:"Вопрос?",choices:["A","B","C","D"]}]};
    await show(<Games/>);
    expect(host.querySelector(".game-stats")).toBeNull();
    expect(host.textContent).not.toContain("Прочитано книг");
    expect(host.querySelector('a[href="#/account"]')?.textContent).toBe("Мой профиль и достижения");
    expect(host.querySelectorAll(".fact-options button").length).toBe(4);
  });
  it("quiz selection is editable and only advances after confirmation", async () => {
    mocks.game={token:"confirm-token",questions:[{id:"q1",question:"Первый вопрос?",choices:["A","B","C","D"]},{id:"q2",question:"Второй вопрос?",choices:["E","F","G","H"]}]};
    await show(<Games/>);
    expect(button("Далее").disabled).toBe(true);
    await act(async()=>host.querySelectorAll<HTMLButtonElement>(".fact-options button")[1].click());
    expect(host.querySelector(".quiz-question-text")?.textContent).toBe("Первый вопрос?");
    expect(host.querySelectorAll('[aria-pressed="true"]').length).toBe(1);
    await act(async()=>host.querySelectorAll<HTMLButtonElement>(".fact-options button")[2].click());
    await act(async()=>button("Далее").click());
    expect(host.querySelector(".quiz-question-text")?.textContent).toBe("Второй вопрос?");
    expect(host.querySelector("progress")?.value).toBe(1);
    expect(button("Далее").disabled).toBe(true);
    expect(document.activeElement).toBe(host.querySelector(".quiz-question-text"));
  });
  it("submits selected answers once and displays source review", async () => {
    mocks.game={token:"finish-token",questions:[{id:"q1",question:"Вопрос?",choices:["A","B","C","D"]}]};
    await show(<Games/>);
    await act(async()=>host.querySelectorAll<HTMLButtonElement>(".fact-options button")[1].click());
    await act(async()=>button("Далее").click());
    mocks.api.mockResolvedValue({perfect:true,correct:1,total:1,review:[{id:"q1",answer:1,choices:["A","B","C","D"],explanation:"Разбор ответа",source:"https://ru.wikipedia.org/wiki/Test",online:true}]});
    await act(async()=>{button("Завершить тест").click();button("Завершить тест").click();});
    expect(mocks.api).toHaveBeenCalledTimes(1);
    expect(mocks.api).toHaveBeenCalledWith("games/quiz/","POST",{token:"finish-token",answers:[1]});
    expect(host.textContent).toContain("Идеально! +1 уровень");
    expect(host.querySelector("details a")?.getAttribute("rel")).toBe("noopener noreferrer");
  });
  it("failed grading keeps answers so the same round can be submitted again", async () => {
    mocks.game={token:"retry-token",questions:[{id:"q1",question:"Вопрос?",choices:["A","B","C","D"]}]};
    await show(<Games/>);
    await act(async()=>host.querySelectorAll<HTMLButtonElement>(".fact-options button")[0].click());
    await act(async()=>button("Далее").click());
    mocks.api.mockRejectedValue(new Error("Сеть недоступна"));
    await act(async()=>button("Завершить тест").click());
    expect(host.querySelector('[role="alert"]')?.textContent).toBe("Сеть недоступна");
    expect(button("Завершить тест").disabled).toBe(false);
    await act(async()=>button("Завершить тест").click());
    expect(mocks.api).toHaveBeenLastCalledWith("games/quiz/","POST",{token:"retry-token",answers:[0]});
  });

});
