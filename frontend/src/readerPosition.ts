import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { api } from "./core";

type Layout = "chapters" | "continuous";
type Target = { index: number; within?: number; offset?: number; top?: boolean };

export function useReaderPosition(book: any, chapters: any[] | undefined, route: string, user: any) {
  const [layout, setLayout] = useState<Layout>(
    () => localStorage.readerLayout === "continuous" ? "continuous" : "chapters",
  );
  const [index, setIndex] = useState(0);
  const [target, setTarget] = useState<Target | null>(null);
  const papers = useRef<(HTMLElement | null)[]>([]);
  const bar = useRef<HTMLDivElement>(null);
  const initialized = useRef(false);
  const current = useRef(0);
  const variant = /^c\d+$/.test(route || "") ? "" : route || "";
  const queue = useRef(Promise.resolve());
  const line = () => (document.querySelector("header")?.offsetHeight || 0) + (bar.current?.offsetHeight || 0) + 14;

  function jump(i: number, location: Partial<Target> = {}) {
    current.current = i;
    setIndex(i);
    setTarget({ index: i, ...location });
  }

  function anchor() {
    let i = current.current;
    const reference = line();
    if (layout === "continuous" && chapters?.length) {
      let low = 0, high = chapters.length - 1;
      while (low < high) {
        const middle = Math.ceil((low + high) / 2);
        const paper = papers.current[middle];
        if (paper && paper.getBoundingClientRect().top <= reference + 1) low = middle;
        else high = middle - 1;
      }
      i = low;
    }
    const rect = papers.current[i]?.getBoundingClientRect();
    return {
      index: i,
      within: rect ? Math.max(0, Math.round(reference - rect.top)) : 0,
      offset: Math.round(window.scrollY),
    };
  }

  useLayoutEffect(() => {
    if (!chapters?.length || !book || initialized.current) return;
    initialized.current = true;
    const saved = book.state.progress || {};
    if (/^c\d+$/.test(route || "")) {
      jump(Math.min(Number(route.slice(1)), chapters.length - 1));
    } else if (saved.version === book.version && saved.variant === variant) {
      const i = chapters.findIndex((ch) => ch.id === saved.chapter);
      if (i >= 0) jump(i, { within: saved.within, offset: saved.offset });
    }
  }, [book, chapters, route, variant]);

  useLayoutEffect(() => {
    if (!target) return;
    const paper = papers.current[target.index];
    if (paper) {
      let y = paper.getBoundingClientRect().top + window.scrollY - line();
      if (target.within !== undefined) y += Math.min(target.within, paper.offsetHeight - 1);
      else if (target.offset !== undefined) {
        // Older builds saved a page offset in single-chapter layout.
        const first = papers.current[0];
        y = target.offset + (layout === "continuous" && first
          ? paper.getBoundingClientRect().top - first.getBoundingClientRect().top : 0);
      }
      window.scrollTo(0, target.top ? 0 : Math.max(0, y));
    }
    setTarget(null);
  }, [target, layout]);

  useEffect(() => {
    if (!chapters?.length || !book || target) return;
    let timer: ReturnType<typeof setTimeout>;
    let frame = 0;
    let latest: ReturnType<typeof anchor> | null = null;
    const flush = () => {
      if (!latest || !user) return;
      const { index: i, ...position } = latest;
      latest = null;
      const progress = { ...position, version: book.version, variant, chapter: chapters[i].id };
      queue.current = queue.current.then(() => api("books/" + book.id + "/state/", "PUT", { progress })).catch(() => {});
    };
    function capture() {
      frame = 0;
      latest = anchor();
      current.current = latest.index;
      setIndex(latest.index);
      clearTimeout(timer);
      timer = setTimeout(flush, 400);
    }
    function onScroll() {
      if (!frame) frame = requestAnimationFrame(capture);
    }
    capture();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      clearTimeout(timer);
      window.removeEventListener("scroll", onScroll);
      flush();
    };
  }, [book, chapters, layout, target, user, variant]);

  function chooseLayout(next: Layout) {
    if (next === layout) return;
    const place = anchor();
    localStorage.readerLayout = next;
    setLayout(next);
    jump(place.index, { within: place.within, top: window.scrollY === 0 && place.index === 0 });
  }

  return { layout, index, bar, papers, chooseLayout, jump, anchor, variant };
}
