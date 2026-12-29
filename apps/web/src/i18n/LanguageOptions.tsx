// XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
import { UI_LOCALES } from "./locale.ts";
import { uiNames } from "./messages/xiaogu.ts";

export function LanguageOptions() {
  return UI_LOCALES.map((code) => <option key={code} lang={code} value={code}>{uiNames[code]}</option>);
}
