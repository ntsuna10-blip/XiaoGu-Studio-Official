// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** How many online generations the owner allows. The app never guesses what they cost. */
import { useState } from "react";
import { useI18n } from "../../i18n/I18nProvider.tsx";
import { ONLINE_LIMIT, onlineCount } from "./careModel.ts";

export function OnlinePanel({ remaining, disabled, onAllow }: {
  remaining: number;
  disabled: boolean;
  onAllow: (count: number) => void;
}) {
  const { t } = useI18n();
  const [text, setText] = useState("1");
  const count = onlineCount(text);
  return (
    <section className="xg-sov-panel" aria-labelledby="xg-online-title">
      <div className="xg-sov-row">
        <div className="xg-care-inline">
          <strong id="xg-online-title">{t("care.online")}</strong>
          <span role="status">{remaining ? t("care.online.left", { count: remaining }) : t("care.online.none")}</span>
        </div>
        <form className="xg-care-inline" onSubmit={(event) => { event.preventDefault(); if (count) onAllow(count); }}>
          <label className="xg-care-inline">
            <span>{t("care.online.count")}</span>
            <input type="number" min={1} max={ONLINE_LIMIT} step={1} value={text} disabled={disabled}
              onChange={(event) => setText(event.target.value)} />
          </label>
          <button type="submit" className="xg-btn-secondary" disabled={disabled || !count}>{t("care.online.allow")}</button>
          <button type="button" className="xg-btn-secondary" disabled={disabled || !remaining} onClick={() => onAllow(0)}>
            {t("care.online.clear")}
          </button>
        </form>
      </div>
      <p className="xg-care-note">{t("care.online.note")}</p>
    </section>
  );
}
