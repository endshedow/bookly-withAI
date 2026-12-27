import React, { useState } from "react";
import Profile from "./profile";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { PenLine, Plus, ArrowRight } from "lucide-react";
import { useApp, api, go, useLoad, Card, Status, Field, Chips } from "./core";
export function Account({ mode, uid, token }: any) {
  const { t, user, U, run, N } = useApp(),
    [view, V] = useState("login"),
    [busy, B] = useState(false);
  async function submit(e: any) {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.currentTarget));
    B(true);
    await run(async () => {
      if (mode === "confirm" || mode === "reset") {
        await api("auth/" + mode + "/", "POST", { ...f, uid, token });
        N(t("Готово", "Done"));
        go("account");
        return;
      }
      if (user) {
        const next = await api("auth/me/", "PATCH", {
          bio: f.bio,
          preferences: { ...user.preferences, personal: f.personal === "on" },
        });
        U(next);
        N(t("Профиль сохранён", "Profile saved"));
        return;
      }
      if (view === "forgot") {
        await api("auth/password-reset/", "POST", f);
        N(
          t(
            "Если адрес зарегистрирован, ссылка отправлена",
            "If the address is registered, a link has been sent",
          ),
        );
        return;
      }
      const u = await api("auth/" + view + "/", "POST", f);
      U(u);
      go(sessionStorage.afterLogin || "home");
      delete sessionStorage.afterLogin;
    });
    B(false);
  }
  const special = mode !== "account";
  if (!special && user) return <Profile key={user.id}/>;
  return (
    <div className="narrow">
      <div className="eyebrow">LITORA ID</div>
      <h1>
        {special
          ? mode === "reset"
            ? t("Новый пароль", "New password")
            : t("Подтвердить почту", "Confirm email")
          : user
            ? user.username
            : view === "login"
              ? t("С возвращением", "Welcome back")
              : view === "forgot"
                ? t("Сброс пароля", "Password reset")
                : t("Стать читателем", "Join the library")}
      </h1>
      <form className="panel" onSubmit={submit}>
        {special ? (
          <>
            {mode === "reset" && (
              <Field label={t("Новый пароль", "New password")}>
                <input name="password" type="password" minLength={8} required />
              </Field>
            )}
          </>
        ) : user ? (
          <>
            <p>{user.email}</p>
            <Field label={t("О себе", "Biography")}>
              <textarea defaultValue={user.bio} name="bio" />
            </Field>
            <label>
              <input
                name="personal"
                type="checkbox"
                defaultChecked={user.preferences.personal !== false}
              />{" "}
              {t("Персональные рекомендации", "Personalized recommendations")}
            </label>
          </>
        ) : (
          <>
            {view !== "forgot" && (
              <Field label={t("Имя пользователя", "Username")}>
                <input name="username" autoComplete="username" required />
              </Field>
            )}
            {view !== "login" && (
              <Field label="Email">
                <input name="email" type="email" required />
              </Field>
            )}
            {view !== "forgot" && (
              <Field label={t("Пароль", "Password")}>
                <input
                  type="password"
                  name="password"
                  minLength={view === "register" ? 8 : 1}
                  required
                  autoComplete={
                    view === "register" ? "new-password" : "current-password"
                  }
                />
              </Field>
            )}
          </>
        )}
        <button className="primary" disabled={busy}>
          {busy
            ? "…"
            : special
              ? t("Подтвердить", "Confirm")
              : user
                ? t("Сохранить", "Save")
                : view === "login"
                  ? t("Войти", "Sign in")
                  : view === "register"
                    ? t("Зарегистрироваться", "Register")
                    : t("Получить ссылку", "Send link")}
        </button>
      </form>
      {!special && (
        <div className="actions">
          {user ? (
            <>
              <button
                onClick={() =>
                  run(async () => {
                    await api("auth/verify-email/", "POST");
                    N(t("Письмо отправлено", "Email sent"));
                  })
                }
              >
                {user.verified
                  ? "✓ Email"
                  : t("Подтвердить email", "Verify email")}
              </button>
              <button
                onClick={() =>
                  run(async () => {
                    await api("auth/logout/", "POST");
                    U(null);
                    go("home");
                  })
                }
              >
                {t("Выйти", "Sign out")}
              </button>
            </>
          ) : (
            <>
              <button
                onClick={() => V(view === "register" ? "login" : "register")}
              >
                {view === "register"
                  ? t("Уже есть аккаунт", "Already registered")
                  : t("Создать аккаунт", "Create account")}
              </button>
              <button onClick={() => V(view === "forgot" ? "login" : "forgot")}>
                {view === "forgot"
                  ? t("Войти", "Sign in")
                  : t("Забыли пароль?", "Forgot password?")}
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
function Gate() {
  const { t, need } = useApp();
  return (
    <div className="panel">
      <h2>{t("Личный кабинет", "Your workspace")}</h2>
      <p>
        {t(
          "Войдите, чтобы открыть свою библиотеку и студию.",
          "Sign in to open your library and studio.",
        )}
      </p>
      <button className="primary" onClick={need}>
        {t("Войти", "Sign in")}
      </button>
    </div>
  );
}
export function Studio() {
  const { t, user, U, run } = useApp(),
    s = useLoad(user?.is_author ? "author/dashboard/" : ""),
    [kind, K] = useState("book"),
    [days, Days] = useState(7);
  if (!user) return <Gate />;
  if (!user.is_author)
    return (
      <div className="panel">
        <h1>{t("Студия автора", "Author studio")}</h1>
        <p>
          {t(
            "Создайте первую книгу, статью или учебный материал. Авторский профиль открывается сразу.",
            "Create a book, article or lesson. Your author profile activates immediately.",
          )}
        </p>
        <button
          className="primary"
          onClick={() =>
            run(async () =>
              U(await api("auth/me/", "PATCH", { is_author: true })),
            )
          }
        >
          {t("Стать автором", "Become an author")}
        </button>
      </div>
    );
  if (!s.data) return <Status s={s} />;
  const d = s.data;
  return (
    <>
      <div className="eyebrow">AUTHOR STUDIO</div>
      <h1>{t("Студия автора", "Author studio")}</h1>
      <div className="metrics">
        {[
          ["views", t("Просмотры", "Views")],
          ["readers", t("Читатели", "Readers")],
          ["followers", t("Подписчики", "Followers")],
          ["likes", t("Лайки", "Likes")],
          ["finished", t("Прочтения", "Finished works")],
          ["listening", t("Прослушивания", "Listeners")],
          ["downloads", t("Скачивания за месяц", "Monthly downloads")],
        ].map(([k, n]) => (
          <div key={k}>
            <small>{n}</small>
            <strong>{d[k]}</strong>
          </div>
        ))}
      </div>
      <div className="sectiontitle">
        <h2>{t("Публикации", "Publications")}</h2>
        <div className="actions">
          <select
            aria-label="Type"
            value={kind}
            onChange={(e) => K(e.target.value)}
          >
            {[
              ["book", t("Книга", "Book")],
              ["article", t("Статья", "Article")],
              ["education", t("Урок", "Lesson")],
              ["fact", t("Факт", "Fact")],
            ].map(([k, n]) => (
              <option value={k} key={k}>
                {n}
              </option>
            ))}
          </select>
          <a className="primary" href={"#/edit/new/" + kind}>
            <Plus size={16} />
            {t("Создать", "Create")}
          </a>
        </div>
      </div>
      <div className="panel">
        {d.works.length === 0 && (
          <p>
            {t(
              "Здесь появятся ваши публикации и черновики.",
              "Your publications and drafts will appear here.",
            )}
          </p>
        )}
        {d.works.map((b: any) => (
          <div className="row" key={b.id}>
            <a href={"#/book/" + b.id}>{b.title}</a>
            <small>
              {b.status} · v{b.version}
            </small>
            <a className="btn" href={"#/edit/" + b.id}>
              <PenLine size={15} />
              {t("Редактировать", "Edit")}
            </a>
          </div>
        ))}
      </div>
      {d.timeline?.length > 0 && (
        <section className="panel">
          <div className="sectiontitle">
            <h2>{t("Активность читателей", "Reader activity")}</h2>
            <select value={days} onChange={(e) => Days(+e.target.value)}>
              {[1, 7, 30].map((i) => (
                <option key={i} value={i}>
                  {i} {t("дн.", "days")}
                </option>
              ))}
            </select>
          </div>
          <ResponsiveContainer width="100%" height={150}>
            <BarChart
              data={d.timeline.filter(
                (v: any) =>
                  v.kind === "visit" &&
                  Date.now() - Date.parse(v.day) < days * 86400000,
              )}
            >
              <XAxis dataKey="day" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Bar dataKey="total" fill="#669483" />
            </BarChart>
          </ResponsiveContainer>
        </section>
      )}
      {d.works.length > 0 && (
        <section className="panel">
          <h2>{t("Просмотры публикаций", "Publication views")}</h2>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={d.works.slice(0, 8)}>
              <XAxis dataKey="title" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Bar dataKey="views" fill="#6862a9" />
            </BarChart>
          </ResponsiveContainer>
        </section>
      )}
    </>
  );
}
export function Community({ page, id }: any) {
  const { t, user, run, need, N } = useApp(),
    [rev, V] = useState(0),
    [tab, T] = useState("favorite"),
    [query, Q] = useState(""),
    s = useLoad(
      page === "author"
        ? "authors/" + id + "/"
        : page === "collection"
          ? "library/collections/" + id + "/"
          : user
            ? page === "notices"
              ? "notifications/"
              : tab === "history"
                ? "library/history/"
                : "library/"
            : "",
      rev,
    ),
    collections = useLoad(
      user && page === "library" ? "library/collections/" : "",
      rev,
    );
  if (!user && !["author", "collection"].includes(page)) return <Gate />;
  if (!s.data) return <Status s={s} />;
  const d = s.data;
  if (page === "notices")
    return (
      <>
        <h1>{t("Уведомления", "Notifications")}</h1>
        <button
          onClick={() =>
            run(async () => {
              await api("notifications/read-all/", "POST");
              V((x) => x + 1);
            })
          }
        >
          {t("Прочитать все", "Mark all read")}
        </button>
        <div className="panel">
          {!d.length &&
            t("Новых уведомлений пока нет.", "No notifications yet.")}
          {d.map((n: any) => (
            <div className="row" key={n.id}>
              {n.book_id ? (
                <a href={"#/book/" + n.book_id}>{n.message}</a>
              ) : (
                n.message
              )}
              {n.read ? "✓" : "●"}
            </div>
          ))}
        </div>
      </>
    );
  if (page === "author")
    return (
      <>
        <small className="eyebrow">{t("АВТОР", "AUTHOR")}</small>
        <h1>{d.username}</h1>
        <p>{d.bio}</p>
        <div className="actions">
          {d.followers} {t("подписчиков", "followers")}
          {user?.id !== id && (
            <button
              onClick={() =>
                need() &&
                run(async () => {
                  await api(
                    "authors/" + id + "/follow/",
                    d.following ? "DELETE" : "POST",
                  );
                  V((x) => x + 1);
                })
              }
            >
              {d.following
                ? t("Отписаться", "Unfollow")
                : t("Подписаться", "Follow")}
            </button>
          )}
        </div>
        <h2>{t("Произведения", "Works")}</h2>
        <div className="gridbooks">
          {d.books.map((b: any) => (
            <Card b={b} key={b.id} />
          ))}
        </div>
      </>
    );
  if (page === "collection")
    return (
      <>
        <h1>{d.name}</h1>
        <div className="gridbooks">
          {d.results.map((b: any) => (
            <Card b={b} key={b.id} />
          ))}
        </div>
      </>
    );
  const rows = d.filter(
    (b: any) =>
      b.title.toLowerCase().includes(query.toLowerCase()) &&
      (tab === "history" ||
        tab === "all" ||
        (tab === "favorite" && b.state.favorite) ||
        b.state.shelf === tab),
  );
  return (
    <>
      <div className="eyebrow">MY LIBRARY</div>
      <h1>{t("Моя полка", "My library")}</h1>
      <Chips
        value={tab}
        onChange={T}
        items={[
          ["favorite", t("Избранное", "Favorites")],
          ["all", t("Все", "All")],
          ["reading", t("Читаю", "Reading")],
          ["finished", t("Прочитано", "Finished")],
          ["history", t("История", "History")],
          ["collections", t("Коллекции", "Collections")],
        ]}
      />
      {tab === "collections" ? (
        <div className="panel">
          <button
            onClick={() => {
              const name = prompt(t("Название коллекции", "Collection name"));
              if (name)
                run(async () => {
                  await api("library/collections/", "POST", {
                    name,
                    public: confirm(
                      t(
                        "Сделать коллекцию публичной?",
                        "Make collection public?",
                      ),
                    ),
                  });
                  V((x) => x + 1);
                });
            }}
          >
            {t("Создать коллекцию", "Create collection")}
          </button>
          {collections.data?.map((c: any) => (
            <div className="row" key={c.id}>
              <a href={"#/collection/" + c.id}>{c.name}</a>
              <small>
                {c.public ? t("Публичная", "Public") : t("Личная", "Private")}
              </small>
              <button
                onClick={() =>
                  run(async () => {
                    if (
                      confirm(t("Удалить коллекцию?", "Delete collection?"))
                    ) {
                      await api("library/collections/" + c.id + "/", "DELETE");
                      V((x) => x + 1);
                    }
                  })
                }
              >
                ×
              </button>
            </div>
          ))}
        </div>
      ) : (
        <>
          <div className="actions">
            <input
              placeholder={t("Поиск на полке", "Search shelf")}
              value={query}
              onChange={(e) => Q(e.target.value)}
            />
            {tab === "history" && (
              <button
                onClick={() =>
                  run(async () => {
                    if (
                      confirm(
                        t(
                          "Очистить позиции чтения и прослушивания?",
                          "Clear reading and listening positions?",
                        ),
                      )
                    ) {
                      await api("library/history/", "DELETE");
                      V((x) => x + 1);
                    }
                  })
                }
              >
                {t("Очистить", "Clear")}
              </button>
            )}
          </div>
          {!rows.length && (
            <p>{t("На этой полке пока пусто.", "This shelf is empty.")}</p>
          )}
          <div className="gridbooks">
            {rows.map((b: any) => (
              <div key={b.id}>
                <Card b={b} />
                <select
                  aria-label="Shelf"
                  value={b.state.shelf || ""}
                  onChange={(e) =>
                    run(async () => {
                      await api("books/" + b.id + "/state/", "PUT", {
                        shelf: e.target.value,
                      });
                      V((x) => x + 1);
                    })
                  }
                >
                  {[
                    ["", "—"],
                    ["want", t("Хочу прочитать", "Want to read")],
                    ["reading", t("Читаю", "Reading")],
                    ["finished", t("Прочитано", "Finished")],
                    ["listening", t("Слушаю", "Listening")],
                    ["listened", t("Прослушано", "Listened")],
                  ].map(([k, n]) => (
                    <option key={k} value={k}>
                      {n}
                    </option>
                  ))}
                </select>
                {collections.data?.length > 0 && (
                  <select
                    aria-label="Add to collection"
                    value=""
                    onChange={(e) => {
                      const k = e.target.value;
                      if (k)
                        run(async () => {
                          const c = await api("library/collections/" + k + "/");
                          await api("library/collections/" + k + "/", "PATCH", {
                            books: [...c.results.map((x: any) => x.id), b.id],
                          });
                          N(t("Добавлено", "Added"));
                        });
                    }}
                  >
                    <option value="">
                      {t("В коллекцию…", "Add to collection…")}
                    </option>
                    {collections.data.map((c: any) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            ))}
          </div>
        </>
      )}
    </>
  );
}
