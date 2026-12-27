import React, { useEffect, useRef, useState } from "react";
import { ArrowRight, Check, Trophy, Sparkles, RotateCcw, BookOpen, CheckCircle2 } from "lucide-react";
import { useApp, useLoad, api, Status } from "./core";

export default function Games() {
  const { t, lang, user, need } = useApp();
  const [round, Next] = useState(0), [restart, Restart] = useState(false);
  const [answers, A] = useState<number[]>([]), [selected, Select] = useState<number | null>(null);
  const [result, R] = useState<any>(null), [busy, B] = useState(false), [error, E] = useState("");
  const locked = useRef(false), question = useRef<HTMLHeadingElement>(null);
  const game = useLoad(user ? "games/quiz/?lang=" + lang + (restart ? "&restart=1" : "") : "", round);
  useEffect(() => { A([]); Select(null); R(null); E(""); locked.current = false; }, [game.data?.token]);
  useEffect(() => { if (answers.length) question.current?.focus({ preventScroll: true }); }, [answers.length]);
  if (!user) return <section className="panel narrow quiz-welcome"><span className="quiz-icon"><Sparkles size={25}/></span><h1>{t("Мини-игры", "Mini games")}</h1><p>{t("Небольшая пауза для любопытства. Войди, чтобы играть и сохранять достижения.", "A little break for your curiosity. Sign in to play and save your achievements.")}</p><button className="primary" onClick={need}>{t("Войти", "Sign in")}<ArrowRight size={16}/></button></section>;
  if (!game.data) return <><Status s={game}/>{game.error && <button onClick={() => Next(n => n + 1)}>{t("Повторить загрузку", "Retry loading")}</button>}</>;
  const questions = game.data.questions;
  const current = questions[answers.length];
  const finish = async () => {
    if (locked.current) return;
    locked.current = true; B(true); E("");
    try { R(await api("games/quiz/", "POST", { token: game.data.token, answers })); }
    catch (e: any) { E(e.message); }
    finally { locked.current = false; B(false); }
  };
  const retry = (reset = false) => { Restart(reset); Next(value => value + 1); A([]); Select(null); R(null); E(""); };
  const advance = () => {
    if (selected === null) return;
    A(old => old.length === answers.length ? [...old, selected] : old); Select(null);
  };
  return <section className="game-page">
    <div className="quiz-heading"><div><div className="eyebrow">LITORA · PLAY & LEARN</div><h1>{t("Пауза с пользой", "A curious little break")}</h1><p>{t("Угадай тему по описанию. Открой для себя что-то новое.", "Guess the topic from its description. Discover something new.")}</p></div><span className="quiz-icon" aria-hidden="true"><Sparkles size={28}/></span></div>
    <div className="quiz-toolbar"><span><BookOpen size={15}/>{questions.length} {t("вопросов", "questions")}</span><span><Trophy size={15}/>{t("Без ошибок → +1 уровень", "Perfect round → +1 level")}</span><a className="quiz-profile-link" href="#/account">{t("Мой профиль и достижения", "My profile & achievements")}<ArrowRight size={14}/></a></div>
    {game.data.provider_unavailable && <p className="quiz-notice" role="status">{t("Сегодня играем по сохранённым материалам: онлайн-источник недоступен.", "Playing with saved material today: the online source is unavailable.")}</p>}
    <div className="panel game-question">
      {!!questions.length && !result && <div className="quiz-progress"><div><span>{t("Прогресс раунда", "Round progress")}</span><b>{answers.length} / {questions.length}</b></div><progress max={questions.length} value={answers.length} aria-label={t("Прогресс раунда", "Round progress")}/></div>}
      {error && <p className="quiz-notice" role="alert">{error}</p>}
      {!questions.length ? <div className="quiz-end"><BookOpen size={32}/><h2>{t("Все доступные темы уже встречались", "You have seen all available topics")}</h2><p>{t("Загрузи новые позже или начни заново с повторами.", "Fetch new ones later, or start over with repeats.")}</p><div className="actions"><button className="primary" onClick={() => retry()}>{t("Загрузить новые", "Fetch new topics")}</button><button onClick={() => retry(true)}>{t("Начать заново с повторами", "Start over with repeats")}</button></div></div> :
      result ? <div className="quiz-result"><div className="quiz-end"><span className="quiz-icon"><Trophy size={30}/></span><div className="quiz-score">{result.correct}<span> / {result.total}</span></div><h2>{result.perfect ? t("Идеально! +1 уровень", "Perfect! +1 level") : t("С каждым раундом — больше открытий", "Every round brings new discoveries")}</h2><p>{result.perfect ? t("Все ответы верны. Достижение уже в профиле.", "Every answer correct. Your achievement is on your profile.") : t("Посмотри разбор и попробуй ещё раз. Уровень даётся за раунд без ошибок.", "Review your answers and try again. A perfect round earns a level.")}</p></div>
      <div className="quiz-review">{result.review.map((q: any, n: number) => <details key={q.id}><summary><span className={answers[n] === q.answer ? "quiz-correct" : "quiz-incorrect"}>{answers[n] === q.answer ? "✓" : "×"}</span><span>{n + 1}. {q.choices[q.answer]}</span></summary><p>{t("Твой ответ: ", "Your answer: ")}{q.choices[answers[n]]}</p><p>{q.explanation}</p><a href={q.source} target="_blank" rel="noopener noreferrer">{t("Источник", "Source")}</a>{q.online && <> · <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a></>}</details>)}</div>
      <button className="primary" onClick={() => retry()}><RotateCcw size={16}/>{t("Новый случайный тест", "New random quiz")}</button></div> :
      current ? <div className="quiz-step" key={current.id}><div className="quiz-question-meta"><span>{t("Вопрос", "Question")} {answers.length + 1} / {questions.length}</span><span>{current.online ? "Wikipedia" : "LITORA"}</span></div><h2 className="quiz-question-text" ref={question} tabIndex={-1}>{current.question}</h2><div className="fact-options" role="group" aria-label={t("Варианты ответа", "Answer choices")}>{current.choices.map((choice: string, index: number) => <button className={selected === index ? "quiz-selected" : ""} aria-pressed={selected === index} key={current.id + index} onClick={() => Select(index)}><span className="quiz-letter" aria-hidden="true">{String.fromCharCode(65 + index)}</span><span>{choice}</span>{selected === index && <Check size={17}/>}</button>)}</div><div className="quiz-bottom"><small>{t("Выбери один ответ", "Choose one answer")}</small><button className="primary" disabled={selected === null} onClick={advance}>{t("Далее", "Continue")}<ArrowRight size={17}/></button></div></div> :
      <div className="quiz-end"><CheckCircle2 size={36}/><h2 ref={question} tabIndex={-1}>{t("Ответы записаны", "Answers recorded")}</h2><p>{t("Готов узнать результат?", "Ready to see your score?")}</p><button className="primary" disabled={busy} onClick={finish}>{busy ? t("Проверяем…", "Checking…") : t("Завершить тест", "Finish quiz")}<ArrowRight size={16}/></button></div>}
    </div>
    <p className="quiz-footnote">{t("Темы последних 500 вопросов не повторяются. Ответы проверяются после завершения раунда.", "Your last 500 topics are excluded. Answers are checked at the end of the round.")}</p>
  </section>;
}
