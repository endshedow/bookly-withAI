import React, { useState, useEffect, lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";
import {
  BookOpen,
  Headphones,
  LibraryBig,
  Compass,
  PenLine,
  Search,
  Sun,
  Moon,
  UserRound,
  ArrowUpRight,
  ArrowRight,
  Menu,
  X,
  Bell,
  Globe2,
  Bookmark,
  House,
  Newspaper,
  GraduationCap,
  Sparkles,
  Gamepad2,
} from "lucide-react";
import { C, api, go, useLoad, useApp, Card, Status, Chips } from "./core";
import { Account, Community, Studio } from "./social";
import { Detail, Reader, Player } from "./reading";
import FactFeed from "./facts";
import Games from "./games";
import { HashRouter, useLocation } from "react-router-dom";
import i18next from "i18next";
import ru from "./locales/ru/translation.json";
import en from "./locales/en/translation.json";
import "./style.css";
import "./polish.css";
i18next.init({
  resources: { ru: { translation: ru }, en: { translation: en } },
  lng: localStorage.lang || "ru",
  fallbackLng: "ru",
  keySeparator: false,
  interpolation: { escapeValue: false },
});
const Editor = lazy(() => import("./editor"));
function App() {
  const route = useLocation().pathname.slice(1) || "home";
  const [lang, L] = useState(localStorage.lang || "ru"),
    [theme, T] = useState(localStorage.theme || "light"),
    [user, U] = useState<any>(null),
    [notice, N] = useState(""),
    [menu, M] = useState(false),
    [track, P] = useState<any>(null),
    [rev, V] = useState(0);
  const t = (ru: string, en: string) =>
    i18next.t(en, { lng: lang, defaultValue: lang === "ru" ? ru : en });
  useEffect(() => {
    const f = () => {
      M(false);
      scrollTo(0, 0);
    };
    window.addEventListener("hashchange", f);
    api("auth/me/")
      .then(U)
      .catch((e) => N(e.message));
    return () => window.removeEventListener("hashchange", f);
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dataset.theme = theme;
    localStorage.lang = lang;
    localStorage.theme = theme;
  }, [lang, theme]);
  useEffect(() => {
    if (notice) {
      const n = setTimeout(() => N(""), 5000);
      return () => clearTimeout(n);
    }
  }, [notice]);
  const run = async (fn: any) => {
    try {
      return await fn();
    } catch (e: any) {
      N(e.message);
    }
  };
  const need = () => {
    if (!user) {
      sessionStorage.afterLogin = route;
      go("account");
      return false;
    }
    return true;
  };
  const [page, id, extra, token] = route.split("/");
  const nav = [
    ["home", House, t("Главная", "Home")],
    ["books", BookOpen, t("Книги", "Books")],
    ["audio", Headphones, t("Аудиокниги", "Audiobooks")],
    ["articles", Newspaper, t("Статьи", "Articles")],
    ["education", GraduationCap, t("Обучение", "Learn")],
    ["discover", Compass, "Discover"],
    ["games", Gamepad2, t("Мини-игры", "Mini games")],
    ["library", Bookmark, t("Моя полка", "My library")],
    ["studio", PenLine, t("Студия автора", "Author studio")],
  ];
  const ctx = {
    t,
    lang,
    theme,
    user,
    U,
    run,
    need,
    N,
    play: P,
    rev,
    refresh: () => V((x) => x + 1),
  };
  return (
    <C.Provider value={ctx}>
      <header>
        <a className="brand" href="#/home">
          <i>
            <LibraryBig size={23} />
          </i>
          Litora<span>.</span>
        </a>
        <button
          className="mobilemenu icon"
          onClick={() => M(!menu)}
          aria-label="Menu"
        >
          {menu ? <X /> : <Menu />}
        </button>
        <a className="searchlink" href="#/search">
          <Search size={17} />
          {t("Поиск по библиотеке", "Search the library")}
        </a>
        <div className="tools">
          <button onClick={() => L(lang === "ru" ? "en" : "ru")}>
            <Globe2 size={16} />
            {lang.toUpperCase()}
          </button>
          <button
            className="icon"
            aria-label={t("Сменить тему", "Toggle theme")}
            onClick={() => T(theme === "light" ? "dark" : "light")}
          >
            {theme === "light" ? <Moon size={18} /> : <Sun size={18} />}
          </button>
          <a className="icon" aria-label="Notifications" href="#/notices">
            <Bell size={18} />
          </a>
          <a className="account" href="#/account">
            <UserRound size={17} />
            <span>{user?.username || t("Войти", "Sign in")}</span>
          </a>
        </div>
      </header>
      <aside className={menu ? "open" : ""}>
        <small>{t("БИБЛИОТЕКА", "BROWSE")}</small>
        {nav.map(([k, I, s]: any, i) => (
          <React.Fragment key={k}>
            {i === 7 && (
              <small className="second">{t("ЛИЧНОЕ", "WORKSPACE")}</small>
            )}
            <a href={"#/" + k} aria-current={page === k ? "page" : undefined} className={page === k ? "selected" : ""}>
              <I size={19} />
              {s}
            </a>
          </React.Fragment>
        ))}
        <div className="railfoot">
          <span className="dot" />
          Litora Library
        </div>
      </aside>
      <main data-page={page} key={page + "-" + (id || "")}>
        <Suspense fallback={<p>…</p>}>
          {page === "games" ? (<Games />) : page === "discover" ? (
            <FactFeed />
          ) : page === "book" ? (
            <Detail id={id} />
          ) : page === "read" ? (
            <Reader key={id + "/" + (extra || "")} id={id} variant={extra} />
          ) : page === "edit" ? (
            <Editor id={id} kind={extra} />
          ) : ["account", "confirm", "reset"].includes(page) ? (
            <Account mode={page} uid={id} token={extra} />
          ) : page === "studio" ? (
            <Studio />
          ) : ["library", "author", "notices", "collection"].includes(page) ? (
            <Community page={page} id={id} />
          ) : (
            <Browse page={page} />
          )}
        </Suspense>
      </main>
      {track && <Player track={track} close={() => P(null)} change={P} />}
      <nav className="bottom">
        {[
          nav[0],
          nav[5],
          nav[6],
          ["search", Search, t("Поиск", "Search")],
          ["account", UserRound, t("Профиль", "Profile")],
        ].map(([k, I, s]: any) => (
          <a key={k} href={"#/" + k} aria-current={page === k ? "page" : undefined} className={page === k ? "selected" : ""}>
            <I size={18} />
            {s}
          </a>
        ))}
      </nav>
      {notice && (
        <div className="toast" role="alert">
          {notice}
          <button onClick={() => N("")} aria-label="Close">
            ×
          </button>
        </div>
      )}
    </C.Provider>
  );
}
function Browse({ page }: any) {
  const { t, user } = useApp(),
    [q, Q] = useState(""),
    [genre, G] = useState(""),
    [lang, L] = useState(""),
    [tab, B] = useState(""),
    [offset, O] = useState(0),
    [previous, A] = useState<any[]>([]);
  const home = page === "home",
    feed = page === "discover",
    key =
      home || page === "books"
        ? "books"
        : page === "audio"
          ? "feed"
          : feed || page === "search"
            ? "feed"
            : page;
  const path =
    key +
    "/?" +
    new URLSearchParams({
      q,
      genre,
      language: lang,
      tab: page === "audio" ? "audio" : tab,
      offset: String(offset),
    });
  const s = useLoad(path),
    hist = useLoad(home && user ? "library/history/" : "");
  function reset(set: any, value: any) {
    A([]);
    O(0);
    set(value);
  }
  const labels: any = {
    books: t("Каталог книг", "Book catalogue"),
    audio: t("Аудиокниги", "Audiobooks"),
    articles: t("Статьи", "Articles"),
    education: t("Обучение", "Learn"),
    search: t("Поиск", "Search"),
    discover: "Discover",
  };
  const rows = [...previous, ...(s.data?.results || [])],
    featured = rows.find((x) => x.title === "Линия прилива") || rows[0];
  return (
    <>
      {home && (
        <>
          <div className="pagehead"><div>
            <div className="eyebrow">LITORA JOURNAL</div>
            <h1>{t("Читальный зал", "Reading room")}</h1></div><p>{t("Твоя следующая история начинается здесь.", "Your next story starts here.")}</p>
          </div>
          <section className="hero">
            <div className="heroart" aria-hidden="true">
              <img className="backbook" src="/static/art/2.webp" />
              <img className="frontbook" src={featured?.cover || "/static/art/0.webp"} />
            </div>
            <div className="herocopy">
              <small>
                <span /> {t("ВЫБОР РЕДАКЦИИ", "EDITOR’S SELECTION")}
              </small>
              <h2>
                {featured?.title || t("Найди свою", "Find your")}
                {!featured && <><br/><em>{t("историю", "next story")}</em></>}
              </h2>
              <p>{featured?.author ? t("Открой новую историю. Автор: ", "Discover a new story. By ") + featured.author : t("Книги, голоса и открытия — в твоём ритме.", "Books, voices and discoveries — at your own pace.")}</p>
              <a
                className="cream"
                href={featured ? "#/book/" + featured.id : "#/books"}
              >
                {t("Открыть книгу", "Explore book")} <ArrowUpRight size={16} />
              </a>
            </div>
          </section>
          <div className="discovery-paths">
            <a href="#/books"><span className="path-symbol"><BookOpen size={21}/></span><span><b>{t("Погрузиться в чтение", "Find your next read")}</b><small>{t("Истории для любого настроения", "Stories for every mood")}</small></span><ArrowUpRight size={18}/></a>
            <a href="#/audio"><span className="path-symbol"><Headphones size={21}/></span><span><b>{t("Переключиться на звук", "Let the story play")}</b><small>{t("Твои книги в новом звучании", "Your books, a new way to enjoy")}</small></span><ArrowUpRight size={18}/></a>
            <a href="#/games"><span className="path-symbol"><Sparkles size={21}/></span><span><b>{t("Размять любопытство", "Follow your curiosity")}</b><small>{t("Небольшая игра, новые открытия", "A little quiz, new discoveries")}</small></span><ArrowUpRight size={18}/></a>
          </div>
        </>
      )}
      <div className="sectiontitle">
        <div>
          {!home && <div className="eyebrow">{t("БИБЛИОТЕКА", "LIBRARY")}</div>}
          {home ? (
            <h2>{t("На книжной полке", "On the bookshelf")}</h2>
          ) : (
            <h1>{labels[page] || "Litora"}</h1>
          )}
        </div>
        {home && (
          <a href="#/books">
            {t("Весь каталог", "View all")} <ArrowRight size={15} />
          </a>
        )}
      </div>
      {!home && (
        <div className="filters">
          <label>
            <Search size={17} />
            <input
              autoFocus={page === "search"}
              placeholder={t(
                "Название, автор или жанр",
                "Title, author or genre",
              )}
              value={q}
              onChange={(e) => reset(Q, e.target.value)}
            />
          </label>
          <select
            aria-label="Language"
            value={lang}
            onChange={(e) => reset(L, e.target.value)}
          >
            <option value="">{t("Все языки", "All languages")}</option>
            <option>ru</option>
            <option>en</option>
          </select>
        </div>
      )}
      {(home || feed || page === "books") && (
        <Chips
          value={tab}
          onChange={(v: string) => reset(B, v)}
          items={[
            ["", t("Все", "All")],
            ["popular", t("Популярное", "Popular")],
            ["new", t("Новинки", "New")],
            ...(user && (home || page === "books") ? [["personal", t("Для вас", "For you")]] : []),
            ...(feed
              ? [
                  ["personal", t("Для вас", "For you")],
                  ["education", t("Обучение", "Learn")],
                  ...(user ? [["following", t("Подписки", "Following")]] : []),
                ]
              : []),
          ]}
        />
      )}
      {s.error ? (
        <Status s={s} />
      ) : !s.data ? (
        <div className="skeleton" />
      ) : rows.length ? (
        <div className="gridbooks">
          {(home ? rows.slice(0, 5) : rows).map((b) => (
            <Card key={b.id} b={b} />
          ))}
        </div>
      ) : (
        <p>{t("Пока ничего не найдено.", "No results yet.")}</p>
      )}
      {!home && s.data?.next != null && (
        <button
          onClick={() => {
            A(rows);
            O(s.data.next);
          }}
        >
          {t("Показать ещё", "Load more")}
        </button>
      )}
      {home && hist.data?.length > 0 && (
        <>
          <h2>{t("Продолжить чтение", "Continue reading")}</h2>
          <div className="gridbooks">
            {hist.data.slice(0, 5).map((b: any) => (
              <Card b={b} key={b.id} />
            ))}
          </div>
        </>
      )}
      {home && (
        <a className="studiocta" href="#/studio">
          <PenLine />
          {t("Написать свою историю", "Write your own story")}
          <ArrowRight />
        </a>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <HashRouter>
    <App />
  </HashRouter>,
);
