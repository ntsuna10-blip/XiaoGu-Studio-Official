// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** Known-fault repair. Adapted from the finished XiaoGu "One-Click Safe Repair" design. */
import { formatDateTime } from "../../i18n/format.ts";
import { useI18n } from "../../i18n/I18nProvider.tsx";
import { hasMessage } from "../../i18n/messages.ts";
import { issueText, safeIssues, type CareIssue, type RepairKind, type RepairReceipt } from "./careModel.ts";
import { SvgIcon } from "./SvgIcon";

const KIND = {
  known_safe_reversible: { label: "care.repair.kind.safe", tone: "candidate", icon: "xg-status-running" },
  blocked_human_or_guard: { label: "care.repair.kind.guard", tone: "approved", icon: "xg-status-signing" },
  unknown_unverified: { label: "care.repair.kind.unknown", tone: "hold", icon: "xg-status-unknown-hold" },
} as const satisfies Record<RepairKind, unknown>;

export function RepairPanel({ issues, receipts, busy, checking, onRepair, onUndo, onCopy, onDeepCheck }: {
  issues: readonly CareIssue[];
  receipts: readonly RepairReceipt[];
  /** The issue being repaired, or "all". */
  busy: string | null;
  checking: boolean;
  onRepair: (issueIds: string[] | null) => void;
  onUndo: (receiptId: string) => void;
  onCopy: (issue: CareIssue) => void;
  onDeepCheck: () => void;
}) {
  const { t, locale } = useI18n();
  const safe = safeIssues(issues);
  const titleOf = (code: string) => {
    const key = `care.issue.${code}`;
    return t(hasMessage(key) ? key : "care.issue.other");
  };
  return (
    <section className="xg-repair-panel" aria-label={t("care.repair")}>
      <div className="xg-repair-header">
        <strong>{t("care.repair")}</strong>
        {issues.length === 0 ? (
          <span className="xg-badge" data-tone="adopted">
            <SvgIcon id="xg-status-adopted" size={12} />
            <span>{t(checking ? "care.loading" : "care.repair.none")}</span>
          </span>
        ) : safe.length > 0 && (
          <button type="button" className="xg-btn-primary" disabled={busy !== null} onClick={() => onRepair(null)}>
            {busy === "all" ? t("care.repair.busy") : t("care.repair.all", { count: safe.length })}
          </button>
        )}
      </div>
      <p className="xg-care-note">{t("care.repair.note")}</p>
      <div className="xg-repair-list">
        {issues.map((issue) => {
          const kind = KIND[issue.kind];
          const text = issueText(issue, hasMessage);
          return (
            <article key={issue.id} className="xg-repair-card" data-kind={issue.kind}>
              <div className="xg-repair-card-head">
                <strong>{t(text.title)}</strong>
                <span className="xg-badge" data-tone={kind.tone}>
                  <SvgIcon id={kind.icon} size={12} />
                  <span>{t(kind.label)}</span>
                </span>
              </div>
              <div className="xg-repair-meta">
                {issue.title && <span>{issue.title}</span>}
                <span>{t("care.repair.code")}: {issue.code}</span>
              </div>
              {text.detail && <div className="xg-repair-rollback">{t(text.detail, text.params)}</div>}
              <div className="xg-repair-actions">
                {issue.kind === "known_safe_reversible" && (
                  <button type="button" className="xg-btn-secondary" disabled={busy !== null} onClick={() => onRepair([issue.id])}>
                    {busy === issue.id ? t("care.repair.busy") : t("care.repair.one")}
                  </button>
                )}
                <button type="button" className="xg-btn-secondary" onClick={() => onCopy(issue)}>{t("care.repair.copy")}</button>
              </div>
            </article>
          );
        })}
      </div>
      <div className="xg-repair-actions">
        <button type="button" className="xg-btn-secondary" title={t("care.repair.deepHint")} disabled={checking || busy !== null} onClick={onDeepCheck}>
          {t(checking ? "care.loading" : "care.repair.deep")}
        </button>
      </div>
      {receipts.length > 0 && (
        <details className="xg-care-receipts">
          <summary>{t("care.repair.receipts")} ({receipts.length})</summary>
          {receipts.map((receipt) => (
            <div key={receipt.id} className="xg-repair-result" data-outcome={receipt.undone ? "no_change" : receipt.status}>
              <span>{titleOf(receipt.code)} · {receipt.undone ? t("care.repair.undone") : t(`care.result.${receipt.status}`)}</span>
              <time dateTime={receipt.at}>{formatDateTime(locale, new Date(receipt.at))}</time>
              {receipt.undoable && !receipt.undone && (
                <button type="button" className="xg-btn-secondary" disabled={busy !== null} onClick={() => onUndo(receipt.id)}>
                  {t("care.repair.undo")}
                </button>
              )}
            </div>
          ))}
        </details>
      )}
    </section>
  );
}
