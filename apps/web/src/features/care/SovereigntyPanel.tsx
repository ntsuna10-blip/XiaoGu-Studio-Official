// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** Owner stop, continuation and honest storage state. Adapted from the finished XiaoGu sovereignty design. */
import { useI18n } from "../../i18n/I18nProvider.tsx";
import { hasMessage } from "../../i18n/messages.ts";
import type { MessageKey } from "../../i18n/types.ts";
import { activityCount, holdOf, type StopAction, type StopStatus } from "./careModel.ts";
import { SvgIcon } from "./SvgIcon";

export type CareScope = "project" | "all";

export function SovereigntyPanel({ stop, projectId, projectName, scope, busy, saveText, saveFailed, readOnly, onScope, onStop, onResume, onSave, onExportCopy }: {
  stop: StopStatus | undefined;
  projectId: string;
  projectName: string;
  scope: CareScope;
  busy: boolean;
  saveText: string;
  saveFailed: boolean;
  readOnly: boolean;
  onScope: (scope: CareScope) => void;
  onStop: (action: StopAction) => void;
  onResume: () => void;
  onSave: () => void;
  onExportCopy: () => void;
}) {
  const { t } = useI18n();
  const hold = holdOf(stop, scope === "all" ? null : projectId);
  const running = activityCount(stop);
  const lockedByAll = scope === "project" && hold?.scope === "all";
  const items = (stop?.stopped ?? []).filter((item) => scope === "all" || item.projectId === projectId);
  const kindOf = (kind: string) => {
    const key = `care.kind.${kind}`;
    return t(hasMessage(key) ? key as MessageKey : "care.kind.service");
  };
  return (
    <section className="xg-sov-panel" aria-label={t("care.control.aria")}>
      <div className="xg-sov-row">
        <div className="xg-care-inline">
          <label className="xg-care-inline">
            <span>{t("care.scope")}</span>
            <select value={scope} onChange={(event) => onScope(event.target.value as CareScope)}>
              <option value="project">{t("care.scope.project", { name: projectName })}</option>
              <option value="all">{t("care.scope.all")}</option>
            </select>
          </label>
          <span className="xg-badge" data-tone={hold ? "hold" : running ? "approved" : "retired"} role="status">
            <SvgIcon id={hold ? "xg-status-signing" : running ? "xg-status-running" : "xg-status-adopted"} size={12} />
            <span>
              {hold ? t(hold.action === "halt" ? "care.state.held" : "care.state.stopped")
                : running ? t("care.state.running", { count: running }) : t("care.state.idle")}
            </span>
          </span>
        </div>
        <div className="xg-care-inline">
          <button type="button" className="xg-sov-danger" title={t("care.stop.hint")} disabled={busy || hold?.action === "stop" && !hold.unreadable} onClick={() => onStop("stop")}>
            {t("care.stop")}
          </button>
          <button type="button" className="xg-btn-secondary" title={t("care.cancel.hint")} disabled={busy || Boolean(hold)} onClick={() => onStop("cancel")}>
            {t("care.cancel")}
          </button>
          <button type="button" className="xg-btn-secondary" title={t("care.halt.hint")} disabled={busy || Boolean(hold)} onClick={() => onStop("halt")}>
            {t("care.halt")}
          </button>
          <button type="button" className="xg-btn-primary" title={t("care.resume.hint")} disabled={busy || !hold || lockedByAll} onClick={onResume}>
            {t("care.resume")}
          </button>
        </div>
      </div>
      {hold?.unreadable && <div className="xg-sov-warning-note" role="alert">{t("care.state.unreadable")}</div>}
      {lockedByAll && !hold?.unreadable && <div className="xg-sov-warning-note" role="status">{t("care.state.allActive")}</div>}
      <p className="xg-care-note">{t("care.scopeNote")}</p>
      <div className="xg-sov-grid">
        <div className="xg-sov-card">
          <strong>{t("care.stoppedList")}</strong>
          {items.length === 0 ? <span className="xg-care-muted">{t("care.continuation.none")}</span> : (
            <ul className="xg-care-stopped">
              {items.map((item) => (
                <li key={`${item.kind}:${item.id}`} data-outcome={item.outcome}>
                  <span>{kindOf(item.kind)}{item.title ? ` · ${item.title}` : ""}</span>
                  <span className="xg-care-muted">{t(`care.outcome.${item.outcome}`)} · {t(`care.continuation.${item.continuation}`)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="xg-sov-card">
          <strong>{t("care.storage")}</strong>
          <span role="status" data-failed={saveFailed}>{saveText}</span>
          <span className="xg-care-muted">{t("care.storage.local")} · {t("care.storage.localHint")}</span>
          <div className="xg-care-inline">
            <button type="button" className="xg-btn-secondary" disabled={readOnly} onClick={onSave}>{t("care.storage.save")}</button>
            <button type="button" className="xg-btn-secondary" onClick={onExportCopy}>{t("care.storage.copy")}</button>
          </div>
        </div>
      </div>
    </section>
  );
}
