// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** Common actions and the natural-language intent. Adapted from the finished XiaoGu director-flow design. */
import { useState } from "react";
import { useT } from "../../i18n/I18nProvider.tsx";
import { PREFLIGHT_KEYS, type PreflightKey, type PreflightState } from "./careModel.ts";
import { SvgIcon } from "./SvgIcon";

export const QUICK_ACTIONS = ["intent", "review", "retouch", "pipeline", "export", "repair"] as const;
export type QuickAction = (typeof QUICK_ACTIONS)[number];

export function DirectorQuickBar({ blocked, onAction, onUndo }: {
  /** A reason disables the action and explains why. */
  blocked: Partial<Record<QuickAction, string>>;
  onAction: (action: QuickAction) => void;
  onUndo?: () => void;
}) {
  const t = useT();
  return (
    <div className="xg-director-bar" role="group" aria-label={t("care.quick.aria")}>
      <div className="xg-quick-actions">
        {QUICK_ACTIONS.map((action) => (
          <button key={action} type="button" className="xg-btn-secondary" aria-disabled={Boolean(blocked[action])}
            title={blocked[action]} aria-description={blocked[action]}
            onClick={() => !blocked[action] && onAction(action)}>
            {t(`care.quick.${action}`)}
          </button>
        ))}
        <button type="button" className="xg-btn-secondary" disabled={!onUndo} onClick={onUndo}>{t("care.quick.undo")}</button>
      </div>
    </div>
  );
}

export interface ReusableMedia { id: string; title: string }

export function CreativeIntentComposer({ media, checks, selected, onPrepare, onBack }: {
  media: readonly ReusableMedia[];
  checks: Record<PreflightKey, PreflightState>;
  selected: readonly string[];
  onPrepare: (text: string, mediaIds: string[]) => void;
  onBack: () => void;
}) {
  const t = useT();
  const [text, setText] = useState("");
  const [chosen, setChosen] = useState<readonly string[]>(selected);
  const blocked = checks.conditions === "blocked";
  const toggle = (id: string) =>
    setChosen((current) => current.includes(id) ? current.filter((item) => item !== id) : [...current, id]);
  return (
    <section className="xg-creative-composer" aria-label={t("care.intent")}>
      <strong>{t("care.intent")}</strong>
      <textarea className="xg-creative-input" autoFocus value={text} aria-label={t("care.intent")}
        placeholder={t("care.intent.placeholder")} onChange={(event) => setText(event.target.value)} />
      {media.length > 0 && (
        <div className="xg-reuse-strip" role="group" aria-label={t("care.intent.reuse")}>
          <span className="xg-care-muted">{t("care.intent.reuse")}</span>
          {media.map((item) => (
            <button key={item.id} type="button" className="xg-reuse-chip" aria-pressed={chosen.includes(item.id)} onClick={() => toggle(item.id)}>
              {item.title}
            </button>
          ))}
        </div>
      )}
      <div className="xg-preflight-strip" role="list" aria-label={t("care.intent.preflight")}>
        {PREFLIGHT_KEYS.map((key) => (
          <span key={key} role="listitem" className="xg-preflight-item"
            data-ok={checks[key] === "ok" ? "true" : checks[key] === "blocked" ? "false" : undefined}>
            <SvgIcon id={checks[key] === "ok" ? "xg-status-adopted" : checks[key] === "blocked" ? "xg-status-unknown-hold" : "xg-status-candidate"} size={11} />
            <span>{t(`care.check.${key}`)}: {t(`care.check.${checks[key]}`)}</span>
          </span>
        ))}
      </div>
      <p className="xg-care-note">{t(blocked ? "care.intent.blocked" : "care.intent.prepareHint")}</p>
      <div className="xg-care-inline xg-care-end">
        <button type="button" className="xg-btn-secondary" onClick={onBack}>{t("care.intent.back")}</button>
        <button type="button" className="xg-btn-primary" disabled={!text.trim() || blocked} onClick={() => onPrepare(text.trim(), [...chosen])}>
          {t("care.intent.prepare")}
        </button>
      </div>
    </section>
  );
}
