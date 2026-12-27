import React, { useEffect, useState } from "react";
import { BookOpen, Trophy, Sparkles, Heart, PenLine, ArrowRight, LogOut, Mail, Check, Headphones } from "lucide-react";
import { useApp, useLoad, api, go, Field } from "./core";

export default function Profile() {
  const { t, lang, user, U, N } = useApp();
  const [revision, Refresh] = useState(0);
  const state = useLoad("auth/me/?profile=" + user.id, revision);
  const person = state.data || user;
  const stats = person.stats;
  const [bio, Bio] = useState(user.bio || "");
  const [personal, Personal] = useState(user.preferences?.personal !== false);
  const [busy, Busy] = useState(false), [message, Message] = useState(""), [error, ErrorText] = useState("");
  useEffect(() => {
    if (state.data) { Bio(state.data.bio || ""); Personal(state.data.preferences?.personal !== false); }
  }, [state.data]);
  async function save(event: React.FormEvent) {
    event.preventDefault(); Busy(true); Message(""); ErrorText("");
    try {
      const next = await api("auth/me/", "PATCH", { bio, preferences: { ...person.preferences, personal } });
      U(next); Refresh(n => n + 1); Message(t("Изменения сохранены", "Changes saved"));
    } catch (e: any) { ErrorText(e.message); }
    finally { Busy(false); }
  }
  async function verify() {
    Busy(true); ErrorText("");
    try { await api("auth/verify-email/", "POST"); N(t("Письмо отправлено", "Email sent")); }
    catch (e: any) { ErrorText(e.message); }
    finally { Busy(false); }
  }
  async function logout() {
    Busy(true); ErrorText("");
    try { await api("auth/logout/", "POST"); U(null); go("home"); }
    catch (e: any) { ErrorText(e.message); Busy(false); }
  }
  const joined = person.date_joined ? new Date(person.date_joined).toLocaleDateString(lang === "ru" ? "ru-RU" : "en-US", { month: "long", year: "numeric" }) : "";
  return <section className="profile-page">
    <div className="profile-heading"><div><div className="eyebrow">LITORA · {t("ЛИЧНОЕ ПРОСТРАНСТВО", "YOUR SPACE")}</div><h1>{t("Мой профиль", "My profile")}</h1></div><a className="btn" href="#/library"><BookOpen size={17}/>{t("Моя полка", "My library")}<ArrowRight size={16}/></a></div>
    <div className="profile-hero">
      <div className="profile-avatar" aria-hidden="true">{Array.from(String(person.username || "L"))[0].toLocaleUpperCase()}</div>
      <div className="profile-identity"><span className="profile-role">{person.is_author ? t("Читатель и автор", "Reader & author") : t("Читатель", "Reader")}</span><h2>{person.username}</h2><p className="profile-email"><Mail size={15}/>{person.email}</p>{joined && <small>{t("В Литоре с ", "On Litora since ")}{joined}</small>}</div>
      <div className="profile-level"><Sparkles size={22}/><span>{t("Твой уровень", "Your level")}</span><strong>{stats?.level ?? "—"}</strong><small>{t("Каждая история — шаг вперёд", "Every story takes you further")}</small></div>
    </div>
    {state.error && <p role="alert">{state.error} <button onClick={() => Refresh(n => n + 1)}>{t("Обновить профиль", "Refresh profile")}</button></p>}
    <div className="profile-stats" aria-label={t("Статистика читателя", "Reader statistics")}>
      <article><BookOpen size={22}/><strong>{stats?.books ?? "—"}</strong><span>{t("Прочитано книг", "Books finished")}</span><small>{t("Завершённые истории", "Stories you have finished")}</small></article>
      <article><Trophy size={22}/><strong>{stats?.perfect_quizzes ?? "—"}</strong><span>{t("Идеальных викторин", "Perfect quizzes")}</span><small>{t("Без единой ошибки", "Every answer correct")}</small></article>
      <article><Heart size={22}/><strong>{stats?.favorites ?? "—"}</strong><span>{t("В избранном", "Favourites")}</span><small>{t("Книги и материалы на твоей полке", "Saved books and material")}</small></article>
    </div>
    <p className="profile-level-note">{t("Уровень растёт на один за каждую завершённую книгу и каждую идеальную викторину.", "Each finished book and each perfect quiz adds one level.")}</p>
    <div className="profile-columns">
      <form className="panel profile-form" onSubmit={save}><div className="eyebrow">{t("ПАРА СЛОВ О ТЕБЕ", "A LITTLE ABOUT YOU")}</div><h2>{t("Настройки профиля", "Profile settings")}</h2>
        <Field label={t("О себе", "Biography")}><textarea name="bio" maxLength={3000} rows={5} value={bio} onChange={e => Bio(e.target.value)} placeholder={t("Любимые жанры, авторы или книга, которую читаешь сейчас…", "Favourite genres, authors, or the book you are reading…")}/></Field>
        <small className="profile-charcount">{bio.length} / 3000</small>
        <label className="profile-preference"><input name="personal" type="checkbox" checked={personal} onChange={e => Personal(e.target.checked)}/><span><b>{t("Персональные рекомендации", "Personalized recommendations")}</b><small>{t("Интересы определяются автоматически по чтению, прослушиванию, оценкам и избранному", "Interests are learned from reading, listening, ratings and favourites")}</small></span></label>
        <div className="profile-save"><button className="primary" disabled={busy || !state.data}>{busy ? "…" : t("Сохранить изменения", "Save changes")}</button>{message && <span role="status"><Check size={16}/>{message}</span>}</div>
        {error && <p role="alert">{error}</p>}
      </form>
      <div className="profile-side"><section className="panel profile-next"><h2>{t("Продолжим историю?", "What is your next chapter?")}</h2>
        <a href="#/library"><BookOpen size={20}/><span><b>{t("Моя библиотека", "My library")}</b><small>{stats ? stats.reading + " " + t("книг в процессе чтения", "books in progress") : t("Твои книги и закладки", "Your books and bookmarks")}</small></span><ArrowRight size={17}/></a>
        <a href="#/audio"><Headphones size={20}/><span><b>{t("Слушать книги", "Listen to books")}</b><small>{t("Готовые аудиоверсии", "Ready-to-play audiobooks")}</small></span><ArrowRight size={17}/></a>
        <a href="#/games"><Trophy size={20}/><span><b>{t("Новая викторина", "New quiz")}</b><small>{t("Проверь знания и получи уровень", "Test your knowledge and earn a level")}</small></span><ArrowRight size={17}/></a>
        <a href="#/studio"><PenLine size={20}/><span><b>{t("Студия автора", "Author studio")}</b><small>{person.is_author && stats ? stats.publications + " " + t("опубликованных работ", "published works") : t("Начни собственную историю", "Start your own story")}</small></span><ArrowRight size={17}/></a>
      </section><section className="panel profile-access"><h3>{t("Аккаунт", "Account")}</h3><p>{person.verified ? t("Почта подтверждена", "Email verified") : t("Почта пока не подтверждена", "Email not verified yet")}</p>
        {!person.verified && <button disabled={busy} onClick={verify}><Mail size={16}/>{t("Подтвердить email", "Verify email")}</button>}
        <button className="profile-logout" disabled={busy} onClick={logout}><LogOut size={16}/>{t("Выйти из аккаунта", "Sign out")}</button>
      </section></div>
    </div>
  </section>;
}
