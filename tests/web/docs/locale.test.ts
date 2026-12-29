// XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
import test from "node:test";
import assert from "node:assert/strict";
import { detectLocale, LOCALE_KEY, isLocale } from "../../../apps/web/src/i18n/locale.ts";
import { catalogs, translate } from "../../../apps/web/src/i18n/messages.ts";
import { zhCN } from "../../../apps/web/src/i18n/messages/zh-CN/index.ts";
import { enUS } from "../../../apps/web/src/i18n/messages/en-US/index.ts";

// Locale
function withBrowser(languages: string[], saved?: string) {
  const navigatorDescriptor = Object.getOwnPropertyDescriptor(
    globalThis,
    "navigator",
  );
  const storageDescriptor = Object.getOwnPropertyDescriptor(
    globalThis,
    "localStorage",
  );
  Object.defineProperty(globalThis, "navigator", {
    value: { languages },
    configurable: true,
  });
  Object.defineProperty(globalThis, "localStorage", {
    value: {
      getItem: (key: string) => (key === LOCALE_KEY ? (saved ?? null) : null),
      setItem: () => undefined,
    },
    configurable: true,
  });
  return () => {
    if (navigatorDescriptor)
      Object.defineProperty(globalThis, "navigator", navigatorDescriptor);
    else delete (globalThis as { navigator?: unknown }).navigator;
    if (storageDescriptor)
      Object.defineProperty(globalThis, "localStorage", storageDescriptor);
    else delete (globalThis as { localStorage?: unknown }).localStorage;
  };
}

test("Locale — withBrowser / detectLocale", () => {
  // saved preference wins over the browser language
  {
    const restore = withBrowser(["zh-CN"], "en-US");
    try {
      assert.equal(detectLocale(), "en-US");
    } finally {
      restore();
    }
  }
  // Every first open is English, whatever the browser or Windows language is.
  for (const browser of ["zh-CN", "zh-Hant", "en-GB", "ja-JP"]) {
    const restore = withBrowser([browser]);
    try {
      assert.equal(detectLocale(), "en-US");
    } finally {
      restore();
    }
  }
  // Each supported display language is remembered once chosen.
  for (const chosen of ["en-US", "zh-TW", "zh-CN", "ja", "ko"]) {
    const restore = withBrowser(["fr-FR"], chosen);
    try {
      assert.equal(detectLocale(), chosen);
    } finally {
      restore();
    }
  }
  // An invalid saved value falls back to English.
  {
    const restore = withBrowser(["zh-Hant"], "fr-FR");
    try {
      assert.equal(detectLocale(), "en-US");
    } finally {
      restore();
    }
  }
});

// I18n
test("I18n — both catalogs expose exactly the same keys", () => {
  // both catalogs expose exactly the same keys
  {
    assert.deepEqual(Object.keys(enUS).sort(), Object.keys(zhCN).sort());
  }
  // translates stable keys in both locales
  {
    assert.equal(translate("zh-CN", "timeline.track.video"), "画面轨");
    assert.equal(translate("en-US", "timeline.track.video"), "Video track");
  }
  // interpolates named parameters
  {
    assert.equal(
      translate("zh-CN", "timeline.track.audioNumber", { number: 3 }),
      "音频轨 3",
    );
    assert.equal(
      translate("en-US", "timeline.track.audioNumber", { number: 3 }),
      "Audio track 3",
    );
  }
  // selects English plurals by count
  {
    assert.equal(
      translate("en-US", "assistant.reply.showEarlier", { count: 1 }),
      "Show 1 earlier call",
    );
    assert.equal(
      translate("en-US", "assistant.reply.showEarlier", { count: 2 }),
      "Show 2 earlier calls",
    );
  }
  // recognizes supported locale values only
  {
    assert.equal(isLocale("zh-CN"), true);
    assert.equal(isLocale("en-US"), true);
    assert.equal(isLocale("en"), false);
    assert.equal(isLocale(null), false);
  }
});

test("Japanese covers every message with the same placeholders", () => {
  const texts = (entry: string | { one: string; other: string }) =>
    typeof entry === "string" ? [entry] : [entry.one, entry.other];
  const names = (text: string) =>
    [...new Set([...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]))].sort().join();
  for (const [key, source] of Object.entries(catalogs["en-US"])) {
    const target = catalogs.ja[key];
    assert.ok(target, `missing ${key}`);
    for (const text of texts(target)) assert.equal(names(text), names(texts(source).at(-1)!), key);
    // The renderer has no ICU support, so this would be shown as raw code.
    for (const text of [...texts(source), ...texts(target)]) assert.doesNotMatch(text, /,\s*plural\s*,/, key);
  }
});
