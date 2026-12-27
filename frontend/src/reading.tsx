import { useReaderPosition } from "./readerPosition";
import { useDeviceTranslation } from "./deviceTranslation";
import React, { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  ScrollText,
  Languages,
  Bookmark,
  Play,
  Pause,
  Headphones,
  Heart,
  Share2,
  Download,
  ChevronLeft,
  ChevronRight,
  Maximize2,
  X,
  SkipForward,
} from "lucide-react";
import {
  useApp,
  useLoad,
  api,
  http,
  cover,
  go,
  Status,
  Chips,
  Field,
} from "./core";
export function Detail({ id }: any) {
  const { t, lang: uiLang, user, run, need, N, play } = useApp(),
    [v, V] = useState(0),
    s = useLoad("books/" + id + "/", v),
    b = s.data,
    [tab, T] = useState("about"),
    [voice, F] = useState(""),
    [preset, Q] = useState("neutral"),
    [neuralOnly, NeuralOnly] = useState(true),
    [lang, L] = useState(""),
    [review, W] = useState(""),
    [parent, H] = useState(""),
    [poll, P] = useState(0);
  const [revision, EditRevision] = useState<any>(null);
  const [sample, Sample] = useState(""),
    [previewBusy, PB] = useState(false);
  useEffect(
    () => () => {
      if (sample) URL.revokeObjectURL(sample);
    },
    [sample],
  );
  const tr = useLoad(
      b?.allow_translation && b?.status === "published"
        ? "books/" + id + "/translations/"
        : "",
      poll, true,
    ),
    au = useLoad(
      b?.allow_audio && b?.status === "published"
        ? "books/" + id + "/audiobook-options/"
        : "",
      poll, true,
    ),
    cs = useLoad("books/" + id + "/reviews/", v);
  const all = [...(tr.data?.variants || []), ...(au.data?.variants || [])];
  const pending = all.some((j) => ["processing", "pending"].includes(j.status));
  useEffect(() => {
    if (pending) {
      let tm = setTimeout(() => P((x) => x + 1), 2200);
      return () => clearTimeout(tm);
    }
  }, [pending, poll]);
  useEffect(() => {
    api("books/" + id + "/visit/", "POST").catch(() => {});
  }, [id]);
  if (!b) return <Status s={s} />;
  const langId = lang || b.language,
    voiceIds = Object.keys(au.data?.voices || {}).filter(
      (k) => au.data.voices[k] === langId,
    ),
    voiceId = voiceIds.includes(voice) ? voice : voiceIds[0];
  const chosen = all.find(
    (j) =>
      j.kind === "audio" &&
      (j.current_engine || j.status === "completed") &&
      j.options.voice === voiceId &&
      j.options.preset === preset &&
      (voiceId?.startsWith("local-") || (j.options.allow_fallback !== false) === !neuralOnly) &&
      j.options.language === langId,
  );
  const translations = tr.data?.variants || [],
    audio = au.data?.variants || [],
    other = b.language === "ru" ? "en" : "ru";
  const state = (d: any) =>
    need() &&
    run(async () => {
      await api("books/" + id + "/state/", "PUT", d);
      V((x) => x + 1);
    });
  const job = (type: string, data: any) =>
    need() &&
    run(async () => {
      await api("books/" + id + "/" + type + "/generate/", "POST", data);
      P((x) => x + 1);
    });
  const listen = (j: any) => {
    const last = b.state.listening || {};
    play({
      b,
      j,
      index: last.variant === j.id ? last.index || 0 : 0,
      time: last.variant === j.id ? last.time || 0 : 0,
    });
  };
  const jobAction = (j: any) =>
    j.status === "completed" ? (
      j.kind === "audio" ? (
        <button onClick={() => listen(j)}>
          <Play size={15} />
          {t("Слушать", "Listen")}
        </button>
      ) : (
        <a className="btn" href={"#/read/" + id + "/" + j.id}>
          {t("Читать перевод", "Read translation")}
        </a>
      )
    ) : ["failed", "cancelled"].includes(j.status) ? (
      <div>
        <small>{j.error}</small>{" "}
        {j.can_retry && <button
          onClick={() =>
            need() &&
            run(async () => {
              await api("tasks/" + j.id + "/retry/", "POST");
              P((x) => x + 1);
            })
          }
        >
          {t("Повторить", "Retry")}
        </button>}
      </div>
    ) : (
      <span role="status">
        {j.status === "pending" ? t("В очереди", "Queued") : t("Обработка", "Processing")} · {j.progress}%
      </span>
    );
  return (
    <>
      <a href="#/books" className="back">
        ← {t("Каталог книг", "Book catalogue")}
      </a>
      <section className="bookdetail">
        <img className="detailcover" src={cover(b)} alt="" />
        <div>
          <div className="eyebrow">
            {b.genre} · {b.language.toUpperCase()}
          </div>
          <h1>{b.title}</h1>
          <a className="authorlink" href={"#/author/" + b.author_id}>
            {b.author}
          </a>
          <p>{b.description}</p>
          <small>
            {b.chapter_count} {t("глав", "chapters")} · {b.views}{" "}
            {t("просмотров", "views")} · ★ {b.rating?.toFixed(1) || "—"}
          </small>
          <div className="actions">
            <a className="primary" href={"#/read/" + id}>
              <BookOpen size={17} />
              {t("Читать", "Read")}
            </a>
            {b.allow_audio && (
              <button
                onClick={() => {
                  T("audio");
                  document.getElementById("booktabs")?.scrollIntoView();
                }}
              >
                <Headphones size={17} />
                {t("Слушать", "Listen")}
              </button>
            )}
            <button
              aria-label="Bookmark"
              aria-pressed={!!b.state.favorite}
              onClick={() => state({ favorite: !b.state.favorite })}
            >
              <Bookmark
                size={17}
                fill={b.state.favorite ? "currentColor" : "none"}
              />
            </button>
            {user && (
              <button
                aria-label="Hide from recommendations"
                onClick={() =>
                  run(async () => {
                    await api("books/" + id + "/state/", "PUT", {
                      hidden: true,
                    });
                    go("discover");
                  })
                }
              >
                −
              </button>
            )}
            <button
              aria-label="Share"
              onClick={() =>
                run(async () => {
                  await navigator.clipboard.writeText(location.href);
                  N(t("Ссылка скопирована", "Link copied"));
                })
              }
            >
              <Share2 size={16} />
            </button>
          </div>
        </div>
      </section>
      <div id="booktabs">
        <Chips
          value={tab}
          onChange={T}
          items={[
            ["about", t("О книге", "Overview")],
            ["chapters", t("Главы", "Chapters")],
            ...(b.allow_audio ? [["audio", t("Аудиоверсии", "Audio")]] : []),
            ...(b.allow_translation
              ? [["translations", t("Переводы", "Translations")]]
              : []),
            ["reviews", t("Отзывы", "Reviews")],
          ]}
        />
      </div>
      {tab === "about" && (
        <section className="panel">
          <h2>{t("Об издании", "About this edition")}</h2>
          <p>{b.description}</p>
          <p>{b.tags}</p>
          {b.source && (
            <p>
              <a href={b.source} target="_blank" rel="noreferrer">
                {t("Источник", "Source")} ↗
              </a>
            </p>
          )}
          <div className="actions">
            <button onClick={() => state({ liked: !b.state.liked })}>
              <Heart size={16} fill={b.state.liked ? "currentColor" : "none"} />
              {b.likes}
            </button>
            <select
              aria-label="Rating"
              value={b.state.rating || 0}
              onChange={(e) => state({ rating: +e.target.value })}
            >
              <option value="0">{t("Оценить", "Rate")}</option>
              {[1, 2, 3, 4, 5].map((n) => (
                <option key={n} value={n}>
                  {n} ★
                </option>
              ))}
            </select>
            {b.allow_download && (
              <a className="btn" href={"/api/v1/books/" + id + "/download/"}>
                <Download size={16} />
                {t("Скачать", "Download")}
              </a>
            )}
            <button
              onClick={() => {
                if (need()) {
                  const reason = prompt(t("Причина жалобы", "Report reason"));
                  if (reason)
                    run(async () => {
                      await api("books/" + id + "/report/", "POST", { reason });
                      N(t("Жалоба отправлена", "Report sent"));
                    });
                }
              }}
            >
              {t("Пожаловаться", "Report")}
            </button>
          </div>
        </section>
      )}
      {tab === "chapters" && (
        <div className="panel">
          {b.chapters.map((c: any, i: number) => (
            <a className="row" key={c.id} href={"#/read/" + id + "/c" + i}>
              {i + 1}. {c.title}
              <ChevronRight size={16} />
            </a>
          ))}
        </div>
      )}
      {tab === "translations" && (
        <div className="panel">
          <h2>{t("Переводы книги", "Book translations")}</h2>
          <p>
            {t(
              "Готовый перевод можно читать по главам или целиком. При онлайн-переводе текст обрабатывает Google или MyMemory.",
              "Read the translated edition by chapter or continuously. Online translation sends the text to Google or MyMemory.",
            )}
          </p>
          {!tr.data && <Status s={tr} />}
          {translations.map((j: any) => (
            <div className="row" key={j.id}>
              {j.options.language.toUpperCase()} ·{" "}
              {j.options.editorial
                ? t("Редакционный", "Editorial")
                : t("Машинный", "Machine")}
              {jobAction(j)}
              {user?.id === b.author_id && j.status === "completed" && (
                <button
                  onClick={() =>
                    EditRevision({
                      ...j,
                      chapters: j.chapters.map((c: any) => ({ ...c })),
                    })
                  }
                >
                  {t("Исправить", "Revise")}
                </button>
              )}
            </div>
          ))}
          {revision && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                run(async () => {
                  await api(
                    "translations/" + revision.id + "/revise/",
                    "POST",
                    { chapters: revision.chapters },
                  );
                  EditRevision(null);
                  P((x) => x + 1);
                });
              }}
            >
              {revision.chapters.map((c: any, i: number) => (
                <Field key={c.id} label={c.title + " · HTML"}>
                  <textarea
                    value={c.html}
                    onChange={(e) =>
                      EditRevision({
                        ...revision,
                        chapters: revision.chapters.map((x: any, n: number) =>
                          i === n ? { ...x, html: e.target.value } : x,
                        ),
                      })
                    }
                  />
                </Field>
              ))}
              <button>{t("Сохранить редакцию", "Save revision")}</button>
              <button type="button" onClick={() => EditRevision(null)}>
                ×
              </button>
            </form>
          )}
          {tr.data && !translations.some((j: any) => j.options.language === other && (["pending", "processing"].includes(j.status) || j.current_engine)) && (
            <button
              disabled={b.status !== "published"}
              onClick={() => job("translations", { language: other })}
            >
              {t("Создать машинный перевод", "Generate machine translation")} → {other.toUpperCase()}
            </button>
          )}
        </div>
      )}
      {tab === "audio" && (
        <div className="panel">
          <h2>{t("Аудиоверсии", "Audio editions")}</h2>
          {au.error && <p role="alert">{au.error}</p>}
          {au.data?.audio_capabilities && (!au.data.audio_capabilities.ffmpeg || !au.data.audio_capabilities.ffprobe) &&
            <div role="alert"><p>{t("Для создания озвучки установи FFmpeg и espeak-ng, затем перезапусти сайт. На Kali/Debian:", "Install FFmpeg and espeak-ng, then restart the site. On Kali/Debian:")}</p><code>sudo apt install ffmpeg espeak-ng</code></div>}
          <p>{t("Для естественной речи выбери нейронный голос и сначала нажми «Проба голоса». Локальные голоса звучат механически.", "For natural speech, choose a neural voice and preview it first. Local voices sound mechanical.")}</p>
          {audio.map((j: any) => (
            <div className="row" key={j.id}>
              <span>
                {j.options.voice} · {j.options.preset}
                {j.options.allow_fallback === false && <small> · {t("Только нейронный", "Neural only")}</small>}
                {j.fallback_used && <small> · {t("Использован резервный локальный голос", "Local fallback voice used")}</small>}
              </span>
              {jobAction(j)}{" "}
              {j.status === "completed" && b.allow_download && (
                <a
                  href={"/api/v1/audiobooks/" + j.id + "/download/"}
                  aria-label="Download audiobook"
                >
                  <Download size={17} />
                </a>
              )}
            </div>
          ))}
          <div className="actions">
            <select
              aria-label="Language"
              value={langId}
              onChange={(e) => L(e.target.value)}
            >
              {[
                b.language,
                ...translations
                  .filter((j: any) => j.status === "completed")
                  .map((j: any) => j.options.language),
              ].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
            <select
              aria-label="Voice"
              value={voiceId || ""}
              onChange={(e) => F(e.target.value)}
            >
              {voiceIds.map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
            <select
              aria-label="Preset"
              value={preset}
              onChange={(e) => Q(e.target.value)}
            >
              {(au.data?.presets || []).map((n: string) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </div>
          {!voiceId?.startsWith("local-") && <label className="profile-preference"><input type="checkbox" checked={neuralOnly} onChange={e => { NeuralOnly(e.target.checked); Sample(""); }}/><span><b>{t("Только нейронный голос", "Neural voice only")}</b><small>{t("При сбое покажем ошибку без замены на механический голос. Сними галочку, если нужен локальный резерв.", "If it fails, show an error instead of switching to a mechanical voice. Uncheck to allow local fallback.")}</small></span></label>}
          <p>
            {t(
              "Нейронная озвучка отправляет текст в Microsoft Edge TTS. Фон и скорость меняются в плеере.",
              "Neural narration sends text to Microsoft Edge TTS. Adjust ambience and speed in the player.",
            )}
          </p>
          <div className="actions">
            <button
              disabled={!voiceId || previewBusy}
              onClick={() => {
                if (need()) {
                  PB(true);
                  run(async () => {
                    try {
                      const res = await http.post("voices/preview/",
                        { voice: voiceId, narration_preset: preset, allow_fallback: voiceId?.startsWith("local-") || !neuralOnly }, { responseType: "blob" });
                      Sample(URL.createObjectURL(res.data));
                    } catch (e: any) {
                      if (e.response?.data instanceof Blob) {
                        const message = await e.response.data.text();
                        let data;
                        try { data = JSON.parse(message); } catch { throw Error(message); }
                        throw Error(data.detail || (Array.isArray(data) ? data.join(" ") : message));
                      }
                      throw e;
                    }
                  }).finally(() => PB(false));
                }
              }}
            >
              {previewBusy ? "…" : t("Проба голоса", "Preview voice")}
            </button>
            {sample && <audio controls autoPlay src={sample} />}
          </div>
          {audio.some((j: any) => j.status === "completed") && <p><a className="btn" href="#/audio"><Headphones size={16}/>{t("Книга доступна в аудиокаталоге", "This book is in the audio catalogue")}</a></p>}
          {chosen ? null : (
            <button
              className="primary"
              disabled={!voiceId || b.status !== "published"}
              onClick={() =>
                job("audiobooks", {
                  voice: voiceId,
                  language: langId,
                  narration_preset: preset,
                  allow_fallback: voiceId?.startsWith("local-") || !neuralOnly,
                })
              }
            >
              {t("Создать аудиоверсию", "Generate audio")}
            </button>
          )}
        </div>
      )}
      {tab === "reviews" && (
        <div className="panel">
          <h2>{t("Отзывы читателей", "Reader reviews")}</h2>
          <div className="discussion-list">
            {cs.data?.length === 0 && <p>{t("Начни обсуждение книги.", "Start the discussion.")}</p>}
            {cs.data?.map((c: any) => (
              <article className={"discussion-item " + (c.parent ? "reply" : "")} key={c.id}>
                <div className="comment-avatar" aria-hidden="true">{c.author.slice(0, 1).toUpperCase()}</div>
                <div className="comment-content">
                  <div className="comment-meta"><strong>{c.author}</strong><time>{new Date(c.created).toLocaleDateString(uiLang === "en" ? "en-US" : "ru-RU")}</time></div>
                  {c.parent && <small>↳ {t("Ответ в обсуждении", "Reply in discussion")}</small>}
                  <p>{c.body}</p>
                  <div className="comment-tools"><button onClick={() => { H(c.id); document.getElementById("review-compose")?.scrollIntoView({ behavior: "smooth" }); }}>{t("Ответить", "Reply")}</button>
                  {c.user_id === user?.id && <button onClick={() => run(async () => { await api("comments/" + c.id + "/", "DELETE"); V((x) => x + 1); })}>{t("Удалить", "Delete")}</button>}</div>
                </div>
              </article>
            ))}
          </div>
          {parent && <div className="reply-context">{t("Ответ на комментарий", "Replying to a comment")} <button onClick={() => H("")}>×</button></div>}
          <form id="review-compose" className="review-compose"
            onSubmit={(e) => {
              e.preventDefault();
              if (need())
                run(async () => {
                  await api("books/" + id + "/reviews/", "POST", {
                    body: review,
                    parent,
                  });
                  H("");
                  W("");
                  V((x) => x + 1);
                });
            }}
          >
            <Field
              label={
                parent
                  ? t("Ответ на комментарий", "Reply to comment")
                  : t("Ваш отзыв", "Your review")
              }
            >
              <textarea
                required
                value={review}
                onChange={(e) => W(e.target.value)}
              />
            </Field>
            <button>{t("Отправить", "Post")}</button>
          </form>
        </div>
      )}
    </>
  );
}
export function Reader({ id, variant }: any) {
  const { t, user, run, need, N } = useApp(),
    s = useLoad("books/" + id + "/"),
    b = s.data,
    translated = variant && !/^c\d+$/.test(variant),
    tr = useLoad(translated ? "tasks/" + variant + "/" : ""),
    [font, F] = useState(+(localStorage.readSize || 21)),
    [sepia, S] = useState(localStorage.sepia === "1"),
    [width, W] = useState(localStorage.wide === "1"),
    [marks, M] = useState<any[]>([]),
    [line, L] = useState(+(localStorage.leading || 1.8)),
    [face, A] = useState(localStorage.readerFont || "serif");
  const ch = translated ? tr.data?.chapters : b?.chapters;
  const position = useReaderPosition(b, ch, variant, user);
  const { index: idx, layout, jump } = position;
  const c = ch?.[idx];
  const device = useDeviceTranslation(b?.language, Boolean(!translated && b?.status === "published" && b?.allow_translation));
  useEffect(() => { if (b) M(b.state.marks || []); }, [b]);
  if (!b || !ch) return <Status s={tr.error ? tr : s} />;
  const continuous = layout === "continuous";
  const visibleMarks = marks.filter((m) => (m.variant ?? position.variant) === position.variant
    && (!m.version || m.version === b.version) && ch.some((entry: any) => entry.id === m.chapter));
  const note = () => {
    if (!need() || !c) return;
    const spot = position.anchor();
    const chapter = ch[spot.index];
    const quote = window.getSelection()?.toString().slice(0, 800) || "",
      text = prompt(
        t("Личная заметка к закладке", "Private bookmark note"),
        quote,
      );
    if (text === null) return;
    const next = [
      ...marks,
      {
        id: crypto.randomUUID(),
        chapter: chapter.id,
        title: chapter.title,
        text,
        quote,
        version: b.version,
        within: spot.within,
        offset: spot.offset,
        variant: position.variant,
      },
    ];
    run(async () => {
      await api("books/" + id + "/state/", "PUT", { marks: next });
      M(next);
      N(t("Закладка сохранена", "Bookmark saved"));
    });
  };
  return (
    <section className={"reader " + (sepia ? "sepia" : "")}>
      <a className="back" href={"#/book/" + id}>
        ← {b.title}
      </a>
      <div className="reader-nav" ref={position.bar}>
        <div className="layout-picker" role="group" aria-label={t("Режим чтения", "Reading layout")}>
          <button aria-pressed={!continuous} onClick={() => position.chooseLayout("chapters")}>
            <BookOpen size={16} />{t("По главам", "By chapter")}
          </button>
          <button aria-pressed={continuous} onClick={() => position.chooseLayout("continuous")}>
            <ScrollText size={16} />{t("Сплошной текст", "Continuous")}
          </button>
        </div>
        <select
          aria-label="Chapter" title={t("Перейти к главе", "Go to chapter")}
          value={idx}
          onChange={(e) => jump(+e.target.value)}
        >
          {ch.map((x: any, i: number) => (
            <option key={x.id} value={i}>
              {i + 1}. {x.title}
            </option>
          ))}
        </select>
        {device.available && c && <button className="device-translate"
          disabled={device.progress !== null} onClick={() => device.toggle(c)}>
          <Languages size={16} />
          {device.progress !== null ? t("Перевод", "Translating") + " " + device.progress
            : device.visible(c.id) ? t("Показать оригинал", "Show original")
            : t("Перевести главу", "Translate chapter") + (b.language === "ru" ? " · EN" : " · RU")}
        </button>}
        <button onClick={note} aria-label="Bookmark" title={t("Добавить закладку", "Add bookmark")}>
          <Bookmark size={16} />
        </button>
      </div>
      <div className="readbar">
        <button title={t("Уменьшить шрифт", "Decrease text size")}
          onClick={() =>
            F((n) => {
              localStorage.readSize = Math.max(15, n - 1);
              return +localStorage.readSize;
            })
          }
        >
          A−
        </button>
        <button title={t("Увеличить шрифт", "Increase text size")}
          onClick={() =>
            F((n) => {
              localStorage.readSize = Math.min(36, n + 1);
              return +localStorage.readSize;
            })
          }
        >
          A+
        </button>
        <button aria-pressed={sepia}
          onClick={() => {
            localStorage.sepia = sepia ? "0" : "1";
            S(!sepia);
          }}
        >
          {t("Сепия", "Sepia tone")}
        </button>
        <button title={t("Ширина текста", "Text width")} aria-pressed={width}
          onClick={() => {
            localStorage.wide = width ? "0" : "1";
            W(!width);
          }}
        >
          ↔
        </button>
        <button
          aria-label="Line spacing" title={t("Межстрочный интервал", "Line spacing")}
          onClick={() => {
            const v = line === 1.8 ? 2.2 : 1.8;
            localStorage.leading = v;
            L(v);
          }}
        >
          ↕
        </button>
        <button title={t("Сменить шрифт", "Change typeface")}
          onClick={() => {
            const v = face === "serif" ? "sans-serif" : "serif";
            localStorage.readerFont = v;
            A(v);
          }}
        >
          Aa
        </button>
        <button
          aria-label="Fullscreen" title={t("На весь экран", "Fullscreen")}
          onClick={() =>
            run(() =>
              document.fullscreenElement
                ? document.exitFullscreen()
                : document.documentElement.requestFullscreen(),
            )
          }
        >
          <Maximize2 size={16} />
        </button>
      </div>
      {device.error && <p role="status" className="reader-message">{t(
        "Браузеру не удалось перевести главу. Откройте вкладку «Переводы» на странице книги.",
        "The browser could not translate this chapter. Open Translations on the book page.",
      )}</p>}
      <div className="reader-pages" style={{ maxWidth: width ? 1000 : 770 }}>
        {(continuous ? ch : c ? [c] : []).map((chapter: any, n: number) => {
          const i = continuous ? n : idx;
          const local = device.visible(chapter.id);
          return (
            <article key={chapter.id} className="chapter-page"
              ref={(el) => { position.papers.current[i] = el; }}
              style={{ fontSize: font, lineHeight: line, fontFamily: face }}
              lang={local ? (b.language === "ru" ? "en" : "ru") : translated ? tr.data?.options.language : b.language}>
              <div className="chapter-meta">
                <span>{t("Глава", "Chapter")} {i + 1} / {ch.length}</span>
                <span>{local ? t("Перевод в браузере", "Browser translation")
                  : translated ? (tr.data?.options?.editorial
                    ? t("Редакционный перевод", "Editorial translation")
                    : t("Машинный перевод", "Machine translation")) : b.author}</span>
              </div>
              <h1>{local?.title ?? chapter.title}</h1>
              <div className="chapter-text" dangerouslySetInnerHTML={{ __html: local?.html ?? chapter.html }} />
            </article>
          );
        })}
      </div>
      {!continuous && ch.length > 1 && <div className="actions chapter-turn">
        <button disabled={!idx} onClick={() => jump(idx - 1)}>
          ← {t("Назад", "Previous")}
        </button>
        <span>{idx + 1} / {ch.length}</span>
        <button disabled={idx >= ch.length - 1} onClick={() => jump(idx + 1)}>
          {t("Далее", "Next")} →
        </button>
      </div>}
      {ch.length > 0 && (continuous || idx === ch.length - 1) && b.kind === "book" && <button className="primary" onClick={() => {
        if (need()) run(async () => {
          await api("books/" + id + "/state/", "PUT", { shelf: "finished" });
          N(t("Книга отмечена прочитанной. Уровень обновлён.", "Book marked as finished. Your level has increased."));
        });
      }}>{t("Книга прочитана · +1 уровень", "Finish book · +1 level")}</button>}
      {visibleMarks.map((m) => (
        <div className="row" key={m.id}>
          <button
            onClick={() => {
              const n = ch.findIndex((x: any) => x.id === m.chapter);
              if (n >= 0) {
                jump(n, { within: m.within, offset: m.offset });
              }
            }}
          >
            {m.title} · {m.text}
          </button>
          <button
            onClick={() =>
              run(async () => {
                const next = marks.filter((x) => x.id !== m.id);
                await api("books/" + id + "/state/", "PUT", { marks: next });
                M(next);
              })
            }
          >
            ×
          </button>
        </div>
      ))}
    </section>
  );
}
export function Player({ track, close, change }: any) {
  const { t, user, run } = useApp(),
    { b, j, index } = track,
    a = useRef<HTMLAudioElement>(null),
    bg = useRef<HTMLAudioElement>(null),
    [playing, P] = useState(false),
    [time, T] = useState(0),
    [dur, D] = useState(0),
    [speed, S] = useState(+(localStorage.speed || 1)),
    [amb, A] = useState(localStorage.amb || ""),
    [vol, V] = useState(+(localStorage.bgVol || 0.12)),
    [voice, G] = useState(+(localStorage.voiceVol || 1)),
    [open, O] = useState(false),
    timer = useRef<any>(null),
    last = useRef(0);
  const currentChapter = b.chapters.find(
    (c: any) => c.id === j.chapters[index]?.id,
  );
  const activeSound =
    amb === "auto" ? currentChapter?.atmosphere?.sound || "" : amb;
  const [marks, M] = useState<any[]>(b.state?.marks || []);
  const names = [
    "rain",
    "storm",
    "fire",
    "forest",
    "sea",
    "wind",
    "city",
    "library",
    "space",
    "music",
    "mystery",
  ];
  function save() {
    if (user && a.current && Number.isFinite(a.current.currentTime))
      api("books/" + b.id + "/state/", "PUT", {
        listening: { variant: j.id, index, time: a.current.currentTime },
      }).catch(() => {});
  }
  useEffect(() => {
    if (a.current) {
      a.current.playbackRate = speed;
      a.current.volume = voice;
    }
    localStorage.speed = speed;
    localStorage.voiceVol = voice;
  }, [speed, voice, track]);
  useEffect(() => {
    localStorage.amb = amb;
    localStorage.bgVol = vol;
    if (bg.current) {
      bg.current.volume = vol;
      if (playing && activeSound) bg.current.play().catch(() => {});
      else bg.current.pause();
    }
  }, [playing, amb, activeSound, vol]);
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => {
    if (!("mediaSession" in navigator)) return;
    const m = navigator.mediaSession;
    m.metadata = new MediaMetadata({
      title: b.title,
      artist: b.author,
      album: j.chapters[index]?.title,
    });
    m.setActionHandler("play", () => a.current?.play());
    m.setActionHandler("pause", () => a.current?.pause());
    m.setActionHandler("nexttrack", () => step(index + 1));
    m.setActionHandler("previoustrack", () => step(index - 1));
    return () => {
      for (const k of [
        "play",
        "pause",
        "nexttrack",
        "previoustrack",
      ] as MediaSessionAction[])
        m.setActionHandler(k, null);
    };
  }, [track]);

  const step = (n: number) => {
    if (j.chapters[n]) change({ ...track, index: n, time: 0 });
  };
  return (
    <div className="player">
      <audio
        ref={a}
        src={"/api/v1/audiobooks/" + j.id + "/stream/" + index + "/"}
        onLoadedMetadata={() => {
          const x = a.current!;
          x.currentTime = track.time || 0;
          D(x.duration);
          x.playbackRate = speed;
          x.play().catch(() => P(false));
        }}
        onPlay={() => P(true)}
        onPause={() => {
          P(false);
          save();
        }}
        onTimeUpdate={() => {
          T(a.current!.currentTime);
          if (Date.now() - last.current > 5000) {
            last.current = Date.now();
            save();
          }
        }}
        onEnded={() => step(index + 1)}
      />
      {activeSound && (
        <audio ref={bg} src={"/static/amb/" + activeSound + ".mp3"} loop />
      )}
      <div className="playrow">
        <img src={cover(b)} alt="" />
        <div className="tracktxt">
          <b>{b.title}</b>
          <small>{j.chapters[index]?.title}</small>
        </div>
        <button
          className="icon"
          aria-label="Play or pause"
          onClick={() =>
            playing ? a.current?.pause() : run(() => a.current?.play())
          }
        >
          {playing ? <Pause /> : <Play />}
        </button>
        <input
          aria-label="Seek"
          type="range"
          min="0"
          max={dur || 1}
          value={time}
          onChange={(e) => (a.current!.currentTime = +e.target.value)}
        />
        <small>
          {Math.floor(time / 60)}:
          {String(Math.floor(time % 60)).padStart(2, "0")}
        </small>
        <button aria-label="Settings" onClick={() => O(!open)}>
          ☰
        </button>
        <button
          className="icon"
          aria-label="Close"
          onClick={() => {
            save();
            close();
          }}
        >
          <X size={16} />
        </button>
      </div>
      {open && (
        <div className="actions">
          <select value={index} onChange={(e) => step(+e.target.value)}>
            {j.chapters.map((c: any, i: number) => (
              <option value={i} key={i}>
                {c.title}
              </option>
            ))}
          </select>
          {[-15, 15].map((n) => (
            <button
              key={n}
              onClick={() =>
                (a.current!.currentTime = Math.max(0, Math.min(dur, time + n)))
              }
            >
              {n > 0 ? "+" : ""}
              {n}s
            </button>
          ))}
          <select
            aria-label="Speed"
            value={speed}
            onChange={(e) => S(+e.target.value)}
          >
            {[0.5, 0.75, 1, 1.25, 1.5, 2].map((n) => (
              <option key={n} value={n}>
                {n}×
              </option>
            ))}
          </select>
          <select
            aria-label="Atmosphere"
            value={amb}
            onChange={(e) => A(e.target.value)}
          >
            <option value="">{t("Без фона", "No ambience")}</option>
            <option value="auto">Smart Atmosphere</option>
            {names.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
          <label>
            {t("Фон", "Ambience")}{" "}
            <input
              type="range"
              min="0"
              max="1"
              step=".01"
              value={vol}
              onChange={(e) => V(+e.target.value)}
            />
          </label>
          <label>
            {t("Диктор", "Voice")}{" "}
            <input
              type="range"
              min="0"
              max="1"
              step=".01"
              value={voice}
              onChange={(e) => G(+e.target.value)}
            />
          </label>
          <button
            onClick={() =>
              run(() =>
                document.fullscreenElement
                  ? document.exitFullscreen()
                  : document.querySelector(".player")?.requestFullscreen(),
              )
            }
          >
            ⛶
          </button>
          {user && (
            <button
              onClick={() =>
                run(async () => {
                  const current = await api("books/" + b.id + "/");
                  const next = [
                    ...(current.state.marks || []),
                    {
                      id: crypto.randomUUID(),
                      variant: j.id,
                      index,
                      time,
                      chapter: j.chapters[index].id,
                      title: j.chapters[index].title,
                      text: Math.floor(time) + "s",
                    },
                  ];
                  await api("books/" + b.id + "/state/", "PUT", {
                    marks: next,
                  });
                  M(next);
                })
              }
            >
              {t("Аудиозакладка", "Audio bookmark")}
            </button>
          )}
          {marks.some((m) => m.variant === j.id) && (
            <select
              aria-label="Audio bookmarks"
              value=""
              onChange={(e) => {
                const m = marks.find((x) => x.id === e.target.value);
                if (m) {
                  change({ ...track, index: m.index, time: m.time });
                  if (m.index === index) a.current!.currentTime = m.time;
                }
              }}
            >
              <option value="">⚑</option>
              {marks
                .filter((m) => m.variant === j.id)
                .map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.title} · {m.text}
                  </option>
                ))}
            </select>
          )}
          <select
            aria-label="Sleep timer"
            defaultValue=""
            onChange={(e) => {
              clearTimeout(timer.current);
              if (+e.target.value)
                timer.current = setTimeout(
                  () => a.current?.pause(),
                  +e.target.value * 60000,
                );
            }}
          >
            <option value="">{t("Таймер сна", "Sleep timer")}</option>
            {[5, 15, 30, 60].map((n) => (
              <option key={n} value={n}>
                {n} min
              </option>
            ))}
          </select>
        </div>
      )}
    </div>
  );
}
