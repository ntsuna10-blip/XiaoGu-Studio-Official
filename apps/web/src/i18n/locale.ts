// XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
/** Locale preference is a browser preference, not project business data. */
import type { Locale } from "./types.ts";

export const LOCALE_KEY = "xiaogu.locale.v1";
export const DEFAULT_LOCALE: Locale = "en-US";
export const FALLBACK_LOCALE: Locale = "en-US";
export const UI_LOCALES: readonly Locale[] = ["en-US", "zh-TW", "zh-CN", "ja", "ko"];

export function isLocale(value: unknown): value is Locale {
  return typeof value === "string" && UI_LOCALES.includes(value as Locale);
}

export function isChinese(locale: string) {
  return /^zh(?:-|$)/i.test(locale);
}

/** Plans use the two original persisted language tags, independent of display. */
export function planLanguage(locale: Locale): "zh-CN" | "en-US" {
  return isChinese(locale) ? "zh-CN" : "en-US";
}

export function detectLocale(): Locale {
  try {
    const saved = localStorage.getItem(LOCALE_KEY);
    if (isLocale(saved)) return saved;
  } catch {
    // Web storage may be unavailable.
  }
  return DEFAULT_LOCALE;
}

export function writeLocale(locale: Locale): void {
  try {
    localStorage.setItem(LOCALE_KEY, locale);
  } catch {
    // A rejected preference must not prevent the current session from switching.
  }
}

export function applyDocumentLocale(locale: Locale): void {
  if (typeof document === "undefined") return;
  document.documentElement.lang = locale;
  document.documentElement.dataset.locale = locale;
  const tag = new Intl.Locale(locale) as Intl.Locale & { getTextInfo?: () => { direction: string } };
  document.documentElement.dir = tag.getTextInfo?.().direction === "rtl" ? "rtl" : "ltr";
}
