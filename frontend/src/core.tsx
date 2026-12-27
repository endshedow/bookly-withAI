import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import axios from "axios";
export const http = axios.create({
  baseURL: "/api/v1/",
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
});
let access = "";
http.interceptors.request.use((config) => {
  if (access && !String(config.url).startsWith("auth/"))
    config.headers.Authorization = "Bearer " + access;
  return config;
});
http.interceptors.response.use(
  (response) => {
    if (response.data?.access) {
      access = response.data.access;
      delete response.data.access;
    }
    if (response.config.url === "auth/logout/") access = "";
    return response;
  },
  async (error) => {
    const cfg = error.config;
    if (
      error.response?.status === 401 &&
      access &&
      !cfg._retry &&
      !String(cfg.url).startsWith("auth/")
    ) {
      cfg._retry = true;
      try {
        await http.post("auth/refresh/");
        return http(cfg);
      } catch {
        access = "";
        delete cfg.headers.Authorization;
        return http(cfg);
      }
    }
    throw error;
  },
);
export async function api(path: string, method = "GET", data?: any) {
  try {
    return (await http({ url: path, method, data })).data;
  } catch (e: any) {
    const d = e.response?.data;
    throw Error(
      typeof d === "string" && !d.startsWith("<")
        ? d
        : Array.isArray(d)
          ? d.join(" ")
          : d?.detail || e.message,
    );
  }
}
export const C = createContext<any>({});
export const useApp = () => useContext(C);
export function useLoad(path: string, revision = 0, keepOnRefresh = false) {
  const [state, set] = useState<any>({ data: null, error: "" });
  const lastPath = useRef("");
  useEffect(() => {
    let live = true;
    const keep = keepOnRefresh && lastPath.current === path;
    lastPath.current = path;
    if (!keep) set({ data: null, error: "" });
    if (path)
      api(path)
        .then((data) => live && set({ data, error: "" }))
        .catch((e) => live && set((old: any) => ({ data: keep ? old.data : null, error: e.message })));
    return () => {
      live = false;
    };
  }, [path, revision, keepOnRefresh]);
  return state;
}
export const go = (path: string) => {
  location.hash = "/" + path;
};
export const cover = (b: any) => b.cover || "/static/art/4.webp";
export function Status({ s }: any) {
  const { t } = useApp();
  return <p role="status">{s.error || t("Загрузка…", "Loading…")}</p>;
}
export function Card({ b }: any) {
  return (
    <a className="card" href={"#/book/" + b.id}>
      <div className="jacket">
        <img src={cover(b)} alt="" loading="lazy" />
      </div>
      <small>
        {b.genre || b.kind} · {b.language.toUpperCase()}
      </small>
      <h3>{b.title}</h3>
      <p>{b.author}</p>
    </a>
  );
}
export function Field({ label, children }: any) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}
export function Chips({ items, value, onChange }: any) {
  return (
    <div className="chips">
      {items.map(([v, s]: any) => (
        <button
          key={v}
          className={value === v ? "active" : ""}
          onClick={() => onChange(v)}
        >
          {s}
        </button>
      ))}
    </div>
  );
}
