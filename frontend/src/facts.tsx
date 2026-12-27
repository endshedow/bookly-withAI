import React, { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, ExternalLink } from "lucide-react";
import { useApp, api } from "./core";
export default function FactFeed() {
  const { t, lang } = useApp();
  const [facts, F] = useState<any[]>([]), [index, I] = useState(0);
  const [busy, B] = useState(false), [error, E] = useState("");
  const [meta, M] = useState<any>({}), [start, Start] = useState<number | null>(null);
  const generation = useRef(0), pending = useRef(false);
  async function load(reset = false, restart = false) {
    if (pending.current) return;
    pending.current = true;
    const stamp = generation.current;
    B(true); E("");
    try {
      const data = await api("facts/feed/?lang=" + lang + (restart ? "&restart=1" : ""));
      if (stamp !== generation.current) return;
      M(data);
      F(old => [...(reset ? [] : old), ...data.results]);
      if (reset) I(0);
      else if (data.results.length) I(current => current + 1);
    } catch (e: any) { if (stamp === generation.current) E(e.message); }
    finally { if (stamp === generation.current) { pending.current = false; B(false); } }
  }
  useEffect(() => {
    generation.current++; pending.current = false;
    F([]); I(0); M({}); load(true);
    return () => { generation.current++; };
  }, [lang]);
  const fact = facts[index];
  const move = (step: number) => I(current => Math.max(0, Math.min(facts.length - 1, current + step)));
  return <section className="fact-feed" onTouchStart={e => Start(e.touches[0].clientX)}
    onTouchEnd={e => { if (start !== null) { const distance = e.changedTouches[0].clientX - start; if (Math.abs(distance) > 65) move(distance < 0 ? 1 : -1); Start(null); } }}>
    <div className="eyebrow">DISCOVER · {fact ? index + 1 : 0} / {facts.length}</div><h1>{t("Интересные факты", "Interesting facts")}</h1>
    <p>{t("Новые статьи из Википедии. Последние 500 материалов не повторяются. Ссылки ведут к полному источнику.", "New Wikipedia articles. Your last 500 items are not repeated. Follow each link for the full source.")}</p>
    {meta.provider_unavailable && <p role="status">{t("Источник временно недоступен: используем сохранённые материалы.", "The source is temporarily unavailable: showing saved material.")}</p>}
    {error && <p role="alert">{error}</p>}
    {busy && <p role="status">{t("Загружаем новые материалы…", "Loading new material…")}</p>}
    {fact && <><div className="fact-progress"><span style={{ width: ((index + 1) / facts.length * 100) + "%" }}/></div>
      <article className="fact-card"><small>{fact.online ? t("Википедия · CC BY-SA", "Wikipedia · CC BY-SA") : t("Сохранённый материал LITORA", "Saved LITORA material")}
      {fact.fetched_at && " · " + t("Загружено ", "Retrieved ") + new Date(fact.fetched_at).toLocaleDateString(lang)}</small>
      <h2>{fact.title}</h2><p>{fact.summary}</p>{fact.online && <p><small>{t("Отрывок статьи · ", "Article excerpt · ")}<a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a></small></p>}<a href={fact.source} target="_blank" rel="noopener noreferrer">{t("Проверить источник", "Check source")} <ExternalLink size={16}/></a></article></>}
    {meta.exhausted && <p role="status">{t("Доступные материалы уже просмотрены. Попробуй загрузить новые позже или начни заново.", "You have seen all available material. Try fetching new items later or start over.")}</p>}
    <div className="fact-navigation"><button onClick={() => move(-1)} disabled={!fact || index === 0}><ArrowLeft size={18}/>{t("Назад", "Previous")}</button>
      <a href="#/games" className="btn">{t("Мини-игры", "Mini games")}</a>
      {index < facts.length - 1 ? <button className="primary" onClick={() => move(1)}>{t("Следующий факт", "Next fact")}<ArrowRight size={18}/></button>
      : <button className="primary" disabled={busy} onClick={() => load()}>{t("Загрузить ещё", "Load more")}</button>}</div>
    {meta.exhausted && <button disabled={busy} onClick={() => load(true, true)}>{t("Начать заново с повторами", "Start over with repeats")}</button>}
  </section>;
}
