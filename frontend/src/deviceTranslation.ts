import { useEffect, useRef, useState } from "react";

type Model = { translate(text: string, options: { signal: AbortSignal }): Promise<string>; destroy(): void };
type Engine = {
  availability(options: object): Promise<string>;
  create(options: object): Promise<Model>;
};
type Copy = { title: string; html: string };
const engine = (window as Window & { Translator?: Engine }).Translator;

export function useDeviceTranslation(source: string | undefined, enabled: boolean) {
  const target = source === "ru" ? "en" : "ru";
  const [available, setAvailable] = useState(false);
  const [copies, setCopies] = useState<Record<string, Copy>>({});
  const [shown, setShown] = useState<Record<string, boolean>>({});
  const [progress, setProgress] = useState<string | null>(null);
  const [error, setError] = useState(false);
  const model = useRef<Model | null>(null);
  const active = useRef<AbortController | null>(null);
  useEffect(() => {
    let live = true;
    if (enabled && source && engine)
      engine.availability({ sourceLanguage: source, targetLanguage: target })
        .then((status) => live && setAvailable(status !== "unavailable"))
        .catch(() => {});
    return () => {
      live = false;
      active.current?.abort();
      model.current?.destroy();
      model.current = null;
    };
  }, [enabled, source, target]);

  async function toggle(chapter: Copy & { id: string }) {
    if (!engine || active.current) return;
    setError(false);
    if (copies[chapter.id]) {
      setShown((prev) => ({ ...prev, [chapter.id]: !prev[chapter.id] }));
      return;
    }
    const controller = new AbortController();
    const { signal } = controller;
    active.current = controller;
    setProgress("…");
    try {
      if (!model.current) {
        const instance = await engine.create({
          sourceLanguage: source, targetLanguage: target, signal,
          monitor(m: EventTarget) {
            m.addEventListener("downloadprogress", (event) => {
              if (!signal.aborted) setProgress(Math.round((event as ProgressEvent).loaded * 100) + "%");
            });
          },
        });
        if (signal.aborted) { instance.destroy(); return; }
        model.current = instance;
      }
      const translator = model.current;
      const doc = document.createElement("template");
      doc.innerHTML = chapter.html;
      const walker = document.createTreeWalker(doc.content, NodeFilter.SHOW_TEXT);
      const nodes: Text[] = [];
      while (walker.nextNode()) {
        const node = walker.currentNode as Text;
        if (/\p{L}/u.test(node.data)) nodes.push(node);
      }
      const translate = async (value: string) => {
        const fragments = value.match(/[\s\S]{1,800}(?:\s+|$)|[\s\S]{1,800}/gu) || [];
        let result = "";
        for (const fragment of fragments) {
          const text = fragment.trim();
          if (!text) { result += fragment; continue; }
          const answer = (await translator.translate(text, { signal })).trim();
          if (!answer) throw Error();
          const start = fragment.indexOf(text);
          result += fragment.slice(0, start) + answer + fragment.slice(start + text.length);
        }
        return result;
      };
      const title = await translate(chapter.title);
      for (const [i, node] of nodes.entries()) {
        if (signal.aborted) return;
        setProgress((i + 1) + "/" + nodes.length);
        node.data = await translate(node.data);
      }
      if (!signal.aborted) {
        setCopies((prev) => ({ ...prev, [chapter.id]: { title, html: doc.innerHTML } }));
        setShown((prev) => ({ ...prev, [chapter.id]: true }));
      }
    } catch {
      if (!signal.aborted) setError(true);
    } finally {
      if (!signal.aborted) setProgress(null);
      active.current = null;
    }
  }

  return { available: enabled && available, progress, error, toggle,
    visible: (id: string) => shown[id] ? copies[id] : undefined };
}
