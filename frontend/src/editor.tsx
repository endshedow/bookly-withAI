import React, { useEffect, useState } from "react";
import { EditorContent, useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Image from "@tiptap/extension-image";
import { TableKit } from "@tiptap/extension-table";
import { useApp, useLoad, api, go, Status, Field } from "./core";
const endpoints: any = {
  book: "books",
  article: "articles",
  education: "education",
  fact: "facts",
};
export default function Editor({ id, kind }: any) {
  const { t, user } = useApp(),
    s = useLoad(id !== "new" ? "books/" + id + "/" : "");
  if (!user?.is_author)
    return (
      <a href="#/studio">{t("Открыть студию автора", "Open author studio")}</a>
    );
  if (id !== "new" && !s.data) return <Status s={s} />;
  return (
    <Draft
      initial={s.data}
      kind={kind || s.data?.kind || "book"}
      id={id}
      key={id}
    />
  );
}
function Draft({ initial, kind, id }: any) {
  const { t, run, N, user } = useApp(),
    key = "draft:" + user.id + ":" + kind + ":" + id,
    blank = () => ({
      id: crypto.randomUUID(),
      title: t("Глава 1", "Chapter 1"),
      html: "<p></p>",
    });
  const [d, D] = useState<any>(() => {
    try {
      const cache = JSON.parse(localStorage.getItem(key) || "null");
      if (cache && cache.version === (initial?.version || 0)) return cache;
    } catch {}
    return initial
      ? {
          ...initial,
          chapters: initial.chapters.length ? initial.chapters : [blank()],
        }
      : {
          title: "",
          genre: "",
          description: "",
          tags: "",
          source: "",
          level: "Beginner",
          language: "ru",
          allow_audio: true,
          allow_translation: true,
          allow_download: true,
          version: 0,
          chapters: [blank()],
        };
  });
  const [epoch, E] = useState(0),
    [idx, I] = useState(0),
    [preview, P] = useState(false),
    [busy, B] = useState(false),
    [cover, F] = useState<File | null>(null),
    [savedId, SaveID] = useState(id === "new" ? "" : id);
  const c = d.chapters[idx],
    set = (k: string, v: any) => D((p: any) => ({ ...p, [k]: v })),
    chapter = (changes: any) =>
      D((p: any) => ({
        ...p,
        chapters: p.chapters.map((x: any, i: number) =>
          i === idx ? { ...x, ...changes } : x,
        ),
      }));
  const ed = useEditor(
    {
      extensions: [StarterKit, Image, TableKit],
      content: c.html,
      onUpdate: ({ editor }) => chapter({ html: editor.getHTML() }),
    },
    [idx, c.id, epoch],
  );
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(d));
    } catch {
      N(
        t(
          "Локальное хранилище заполнено. Сохраните на сервер.",
          "Browser storage full. Save to server.",
        ),
      );
    }
  }, [d]);
  function save(publish = false) {
    if (busy) return;
    B(true);
    run(async () => {
      if (!d.title.trim()) throw Error(t("Введите название", "Enter a title"));
      const base = endpoints[kind],
        url = !savedId ? base + "/" : base + "/" + savedId + "/";
      const b = await api(url, !savedId ? "POST" : "PATCH", d);
      SaveID(b.id);
      if (cover) {
        const bitmap = await createImageBitmap(cover);
        const scale = Math.min(1, 720 / bitmap.width, 960 / bitmap.height);
        const canvas = document.createElement("canvas");
        canvas.width = Math.round(bitmap.width * scale);
        canvas.height = Math.round(bitmap.height * scale);
        canvas
          .getContext("2d")!
          .drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        bitmap.close();
        const blob = await new Promise<Blob>((resolve, reject) =>
          canvas.toBlob(
            (x) => (x ? resolve(x) : reject(Error("Invalid image"))),
            "image/png",
          ),
        );
        const form = new FormData();
        form.append("file", blob, "cover.png");
        await api("books/" + b.id + "/cover/", "POST", form);
      }
      if (publish) await api("books/" + b.id + "/publish/", "POST");
      localStorage.removeItem(key);
      N(t("Сохранено", "Saved"));
      go(publish ? "book/" + b.id : "studio");
    }).finally(() => B(false));
  }
  function move(n: number) {
    let list = d.chapters.slice();
    if (idx + n < 0 || idx + n >= list.length) return;
    [list[idx], list[idx + n]] = [list[idx + n], list[idx]];
    set("chapters", list);
    I(idx + n);
  }
  function splitAtCursor() {
    if (!ed) return;
    const { from } = ed.state.selection;
    if (from <= 1 || from >= ed.state.doc.content.size - 1) {
      N(
        t(
          "Поставьте курсор внутрь текста главы",
          "Place the cursor inside the chapter",
        ),
      );
      return;
    }
    const range = ed.view.dom.ownerDocument.createRange(),
      point = ed.view.domAtPos(from);
    range.selectNodeContents(ed.view.dom);
    range.setStart(point.node, point.offset);
    const tail = document.createElement("div");
    tail.append(range.cloneContents());
    range.selectNodeContents(ed.view.dom);
    range.setEnd(point.node, point.offset);
    const head = document.createElement("div");
    head.append(range.cloneContents());
    const list = d.chapters.slice();
    list.splice(
      idx,
      1,
      { ...c, html: head.innerHTML },
      {
        ...blank(),
        title: t("Новая глава", "New chapter"),
        html: tail.innerHTML,
      },
    );
    set("chapters", list);
    I(idx + 1);
  }
  const tools: any[] = [
    ["H2", () => ed?.chain().focus().toggleHeading({ level: 2 }).run()],
    ["B", () => ed?.chain().focus().toggleBold().run()],
    ["I", () => ed?.chain().focus().toggleItalic().run()],
    ["❝", () => ed?.chain().focus().toggleBlockquote().run()],
    ["•", () => ed?.chain().focus().toggleBulletList().run()],
    ["1.", () => ed?.chain().focus().toggleOrderedList().run()],
    [
      "↗",
      () => {
        const href = prompt("https://");
        if (href && /^https?:\/\//i.test(href))
          ed?.chain().focus().setLink({ href }).run();
      },
    ],
    [
      "▧",
      () => {
        const src = prompt("Image URL (https)");
        if (src?.startsWith("https://"))
          ed?.chain().focus().setImage({ src }).run();
      },
    ],
    ["▦", () => ed?.chain().focus().insertTable({ rows: 2, cols: 2 }).run()],
    ["↶", () => ed?.chain().focus().undo().run()],
    ["↷", () => ed?.chain().focus().redo().run()],
  ];
  return (
    <>
      <a className="back" href="#/studio">
        ← {t("Студия автора", "Author studio")}
      </a>
      <h1>{t("Редактор", "Editor")}</h1>
      <div className="panel">
        <Field label={t("Название", "Title")}>
          <input
            value={d.title}
            onChange={(e) => set("title", e.target.value)}
          />
        </Field>
        <Field label={t("Описание", "Description")}>
          <textarea
            value={d.description}
            onChange={(e) => set("description", e.target.value)}
          />
        </Field>
        <div className="actions">
          <Field label={t("Жанр / категория", "Genre / category")}>
            <input
              value={d.genre}
              onChange={(e) => set("genre", e.target.value)}
            />
          </Field>
          <Field label={t("Теги", "Tags")}>
            <input
              value={d.tags}
              onChange={(e) => set("tags", e.target.value)}
            />
          </Field>
          <Field label={t("Язык текста", "Text language")}>
            <select
              value={d.language}
              onChange={(e) => set("language", e.target.value)}
            >
              <option>ru</option>
              <option>en</option>
            </select>
          </Field>
          {kind === "education" && (
            <Field label={t("Уровень", "Level")}>
              <select
                value={d.level}
                onChange={(e) => set("level", e.target.value)}
              >
                {["Beginner", "Intermediate", "Advanced"].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </Field>
          )}
        </div>
        {["article", "fact"].includes(kind) && (
          <Field label={t("Ссылка на источник", "Source URL")}>
            <input
              type="url"
              value={d.source}
              onChange={(e) => set("source", e.target.value)}
            />
          </Field>
        )}
        <Field label={t("Обложка", "Cover image")}>
          <input
            type="file"
            accept="image/*"
            onChange={(e) => F(e.target.files?.[0] || null)}
          />
        </Field>
      </div>
      <section className="panel chapter-workspace">
        <div className="chapter-sidebar">
          <h2>{t("Главы", "Chapters")}</h2>
          <p>{t("Нажми на главу, чтобы редактировать её.", "Select a chapter to edit it.")}</p>
          <div className="chapter-list">
            {d.chapters.map((item: any, number: number) => (
              <button key={item.id} className={"chapter-entry " + (number === idx ? "current" : "")}
                onClick={() => I(number)}>
                <span>{String(number + 1).padStart(2, "0")}</span>
                <strong>{item.title || t("Без названия", "Untitled")}</strong>
              </button>
            ))}
          </div>
          <button className="primary chapter-add" onClick={() => {
            set("chapters", [...d.chapters, { ...blank(), title: t("Глава ", "Chapter ") + (d.chapters.length + 1) }]);
            I(d.chapters.length);
          }}>+ {t("Добавить главу", "Add chapter")}</button>
          <small>{t("Черновик сохраняется автоматически на этом устройстве. После правок нажми «Сохранить» внизу.", "Drafts save automatically on this device. Click Save below to publish your changes.")}</small>
        </div>
        <div className="chapter-editor">
          <div className="chapter-actions">
            <span>{t("Глава", "Chapter")} {idx + 1} / {d.chapters.length}</span>
            <button title={t("Поднять выше", "Move up")} disabled={!idx} onClick={() => move(-1)}>↑</button>
            <button title={t("Опустить ниже", "Move down")} disabled={idx === d.chapters.length - 1} onClick={() => move(1)}>↓</button>
            <button disabled={d.chapters.length < 2} onClick={() => {
              if (!confirm(t("Удалить эту главу?", "Delete this chapter?"))) return;
              set("chapters", d.chapters.filter((_: any, number: number) => number !== idx));
              I(Math.max(0, idx - 1));
            }}>{t("Удалить", "Delete")}</button>
          </div>
        <div className="chapter-file">
          <label>{t("Файл только для этой главы", "File for this chapter only")}
            <input type="file" accept=".txt,.md,.html,.fb2,.epub,.docx,.odt,.pdf,.rtf,.mobi,.azw3"
              onChange={e => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file || busy) return;
                if (ed?.getText().trim() && !confirm(t("Заменить текст выбранной главы содержимым файла? Остальные главы сохранятся.", "Replace this chapter with the file contents? Other chapters will be preserved."))) return;
                B(true);
                run(async () => {
                  if (!d.title.trim()) throw Error(t("Сначала укажи название книги", "Enter a book title first"));
                  const endpoint = endpoints[kind];
                  const book = await api(savedId ? endpoint + "/" + savedId + "/" : endpoint + "/", savedId ? "PATCH" : "POST", d);
                  const form = new FormData();
                  form.append("file", file);
                  await api("books/" + book.id + "/chapters/" + c.id + "/upload/", "POST", form);
                  localStorage.removeItem(key);
                  location.hash = "/edit/" + book.id;
                  location.reload();
                }).finally(() => B(false));
              }}/>
          </label>
          <small>{t("TXT, MD, DOCX, EPUB, PDF и другие текстовые форматы. Заменится только выбранная глава.", "TXT, MD, DOCX, EPUB, PDF and other text files. Only this chapter changes.")}</small>
        </div>
        <Field label={t("Заголовок главы", "Chapter title")}>
          <input
            value={c.title}
            onChange={(e) => chapter({ title: e.target.value })}
          />
        </Field>
        <div className="format">
          {tools.map(([label, fn]) => (
            <button key={label} onClick={fn}>
              {label}
            </button>
          ))}
          <button onClick={() => P(!preview)}>
            {t("Предпросмотр", "Preview")}
          </button>
          <button
            onClick={() =>
              run(() =>
                document.fullscreenElement
                  ? document.exitFullscreen()
                  : document.querySelector(".editorbox")?.requestFullscreen(),
              )
            }
          >
            ⛶
          </button>
        </div>
        <div className="editorbox">
          {preview ? (
            <article
              dangerouslySetInnerHTML={{ __html: ed?.getHTML() || "" }}
            />
          ) : (
            <EditorContent editor={ed} />
          )}
        </div>
        <small>
          {(ed?.getText().trim().match(/\S+/g) || []).length}{" "}
          {t(
            "слов · автосохранение на этом устройстве",
            "words · autosaved on this device",
          )}
        </small>
        </div>
      </section>
      <div className="panel">
        <h2>{t("Права читателей", "Reader permissions")}</h2>
        {[
          ["allow_audio", t("Озвучивание", "Narration")],
          ["allow_translation", t("Перевод", "Translation")],
          ["allow_download", t("Скачивание", "Download")],
        ].map(([k, n]) => (
          <label className="check" key={k}>
            <input
              type="checkbox"
              checked={d[k]}
              onChange={(e) => set(k, e.target.checked)}
            />
            {n}
          </label>
        ))}
        <div className="actions">
          <button disabled={busy} onClick={() => save()}>
            {t("Сохранить", "Save")}
          </button>
          <button
            className="primary"
            disabled={busy}
            onClick={() => save(true)}
          >
            {kind === "fact"
              ? t("На модерацию", "Submit for review")
              : t("Опубликовать", "Publish")}
          </button>
          {initial?.status === "published" && (
            <button
              onClick={() =>
                run(async () => {
                  await api("books/" + id + "/unpublish/", "POST");
                  go("studio");
                })
              }
            >
              {t("Снять с публикации", "Unpublish")}
            </button>
          )}
          {initial && (
            <button
              onClick={() => {
                if (confirm(t("Удалить публикацию?", "Delete publication?")))
                  run(async () => {
                    await api("books/" + id + "/", "DELETE");
                    localStorage.removeItem(key);
                    go("studio");
                  });
              }}
            >
              {t("Удалить", "Delete")}
            </button>
          )}
        </div>
      </div>
    </>
  );
}
