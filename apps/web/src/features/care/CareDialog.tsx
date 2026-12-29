// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** Status & Repair: the one place to stop, continue, repair and start common work. */
import { useCallback, useEffect, useRef, useState } from "react";
import { errorMessage } from "../../backend/api.ts";
import { useI18n } from "../../i18n/I18nProvider.tsx";
import { careApi } from "./careApi.ts";
import { holdOf, preflight, safeIssues, type CareIssue, type CareStatus, type StopAction } from "./careModel.ts";
import { CreativeIntentComposer, DirectorQuickBar, type QuickAction, type ReusableMedia } from "./DirectorFlow";
import { OnlinePanel } from "./OnlinePanel";
import { RepairPanel } from "./RepairPanel";
import { SignoffPanel } from "./SignoffPanel";
import { SovereigntyPanel, type CareScope } from "./SovereigntyPanel";

export interface CareDialogProps {
  projectId: string;
  projectName: string;
  readOnly: boolean;
  saveText: string;
  saveFailed: boolean;
  /** Why an action cannot run now. Repair is decided here, from the scan. */
  blocked: Partial<Record<QuickAction, string>>;
  media: readonly ReusableMedia[];
  selectedMedia: readonly string[];
  onQuickAction: (action: Exclude<QuickAction, "intent" | "repair">) => void;
  onUndo?: () => void;
  onIntent: (text: string, mediaIds: string[]) => void;
  onSave: () => Promise<boolean>;
  onExportCopy: () => void;
  onClose: () => void;
}

export function CareDialog(props: CareDialogProps) {
  const { projectId, readOnly, onClose } = props;
  const { t } = useI18n();
  const dialog = useRef<HTMLDialogElement>(null);
  const [status, setStatus] = useState<CareStatus>();
  const [attached, setAttached] = useState<string | null>(null);
  const native = status?.native?.projectId === projectId ? status.native : undefined;
  const [checking, setChecking] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [scope, setScope] = useState<CareScope>("project");
  const [page, setPage] = useState<"status" | "intent">("status");
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    const element = dialog.current!;
    const previous = document.activeElement as HTMLElement | null;
    element.showModal();
    return () => {
      alive.current = false;
      element.close();
      if (previous?.isConnected) previous.focus();
    };
  }, []);

  const load = useCallback(async (deep = false) => {
    setChecking(true);
    try {
      const next = await careApi.status(deep, undefined, projectId);
      if (alive.current) setStatus(next);
    } catch (reason) {
      if (alive.current) setMessage({ text: errorMessage(reason), ok: false });
    } finally {
      if (alive.current) setChecking(false);
    }
  }, [projectId]);
  useEffect(() => { setAttached(null); void load(); }, [load]);

  const run = async (name: string, work: () => Promise<string | void>) => {
    if (busy) return;
    setBusy(name);
    setMessage(null);
    try {
      const text = await work();
      if (alive.current && text) setMessage({ text, ok: true });
    } catch (reason) {
      if (alive.current) setMessage({ text: errorMessage(reason), ok: false });
    } finally {
      await load();
      if (alive.current) setBusy(null);
    }
  };
  const target = scope === "all" ? null : projectId;
  const held = holdOf(status?.stop, projectId);
  const stopped = held && status?.stop.stopped.find(item =>
    item.kind === "native" && item.projectId === projectId && item.id === native?.promptId);
  const onStop = (action: StopAction | "recheck" | "cancel_native" | "retry_native") => void run(action, async () => {
    const single = action === "recheck" || action === "cancel_native" || action === "retry_native";
    const promptId = single ? native?.promptId : attached;
    const linked = action !== "halt" && !readOnly && promptId && promptId === native?.promptId
      ? { projectId, promptId } : undefined;
    if (single && !linked) throw new Error(t("care.native.unconfirmed"));
    const { results } = await careApi.stop(single ? projectId : target, action, linked);
    if (!linked) return;
    setAttached(null);
    const outcome = results.find(item => item.kind === "native" && item.id === linked.promptId)?.outcome;
    if (outcome !== "finished" && outcome !== "stopped") throw new Error(t("care.native.unconfirmed"));
    return t(outcome === "finished" ? "care.native.finished" : "care.native.cancelled");
  });
  const repair = (issueIds: string[] | null) => void run(issueIds?.[0] ?? "all", async () => {
    const { receipts } = await careApi.repair(issueIds);
    const failed = receipts.find((receipt) => receipt.status !== "verified_fixed" && receipt.status !== "no_change");
    if (failed) throw new Error(t(`care.result.${failed.status}`));
    return receipts.length ? t(`care.result.${receipts[0].status}`) : t("care.quick.noRepair");
  });
  const copy = async (issue: CareIssue) => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(await careApi.evidence(issue.id), null, 2));
      setMessage({ text: t("care.repair.copied"), ok: true });
    } catch (reason) {
      setMessage({ text: errorMessage(reason), ok: false });
    }
  };
  const issues = status?.issues ?? [];
  const blocked = {
    ...props.blocked,
    ...(readOnly ? { intent: t("care.quick.readOnly") } : {}),
    ...(safeIssues(issues).length ? {} : { repair: t("care.quick.noRepair") }),
  };

  return (
    <dialog ref={dialog} className="xg-care-dialog nodrag nopan nowheel" aria-labelledby="xg-care-title"
      onCancel={(event) => { event.preventDefault(); onClose(); }}
      onKeyDown={(event) => event.stopPropagation()} onPointerDown={(event) => event.stopPropagation()}
      onClick={(event) => event.target === event.currentTarget && onClose()}>
      <header>
        <h2 id="xg-care-title">{t("care.title")}{status && <small className="xg-care-muted"> {status.version}</small>}</h2>
        <div className="xg-care-inline">
          <button type="button" className="xg-btn-secondary" disabled={checking} onClick={() => void load()}>
            {t(checking ? "care.loading" : "care.refresh")}
          </button>
          <button type="button" className="xg-btn-secondary" aria-label={t("care.close")} onClick={onClose}>{t("common.close")}</button>
        </div>
      </header>
      <div className="xg-care-body">
        {message && <p className="xg-care-alert" data-tone={message.ok ? "ok" : "failed"} role={message.ok ? "status" : "alert"}>{message.text}</p>}
        {page === "intent" ? (
          <CreativeIntentComposer media={props.media} selected={props.selectedMedia} checks={preflight(status, projectId)}
            onBack={() => setPage("status")} onPrepare={props.onIntent} />
        ) : (
          <>
            <DirectorQuickBar blocked={blocked} onUndo={props.onUndo} onAction={(action) => {
              if (action === "intent") setPage("intent");
              else if (action === "repair") repair(null);
              else props.onQuickAction(action);
            }} />
            <SignoffPanel projectId={projectId} disabled={busy !== null || readOnly} />
            {native && native.state !== "unlinked" && <details className="xg-care-note" open={!!native.promptId}>
              <summary>{t("care.native.title")}</summary>
              <p>{stopped?.outcome === "finished" ? t("care.native.finished")
                : stopped?.outcome === "stopped" ? t("care.native.cancelled") : t(`care.native.${native.state}`)}</p>
              {native.promptId && <div>
                <bdi>{native.promptId}</bdi>
                {stopped?.outcome === "unconfirmed" && <button type="button" className="xg-btn-secondary"
                  disabled={!!busy || checking || readOnly} onClick={() => onStop("recheck")}>
                  {t("care.native.recheck")}
                </button>}
                {held && !held.unreadable && (!stopped || stopped.outcome === "unconfirmed") &&
                  <button type="button" className="xg-sov-danger" disabled={!!busy || checking || readOnly}
                    onClick={() => onStop(stopped ? "retry_native" : "cancel_native")}>
                  {t(stopped ? "care.native.retry" : "care.native.stopOne")}
                </button>}
                {!held && <label>
                  <input type="checkbox" disabled={!!busy || checking || readOnly}
                    checked={attached === native.promptId}
                    onChange={(event) => setAttached(event.target.checked ? native.promptId : null)} />
                  {t("care.native.attach")}
                </label>}
              </div>}
              {native.promptId && <p>{t("care.native.stopScope")}</p>}
              {native.state === "no_receipt" && <p>{t("care.native.budget")}</p>}
            </details>}
            <SovereigntyPanel stop={status?.stop} projectId={projectId} projectName={props.projectName} scope={scope}
              busy={busy !== null || !status} saveText={props.saveText} saveFailed={props.saveFailed} readOnly={readOnly} onScope={setScope}
              onStop={onStop}
              onResume={() => void run("continue", async () => { await careApi.resume(target); })}
              onSave={() => void run("save", async () => { await props.onSave(); })} onExportCopy={props.onExportCopy} />
            {status?.online && <OnlinePanel remaining={status.online.remaining} disabled={busy !== null || readOnly}
              onAllow={(count) => void run("online", async () => { await careApi.allowOnline(projectId, count); })} />}
            <RepairPanel issues={issues} receipts={status?.receipts ?? []} busy={busy} checking={checking} onRepair={repair}
              onUndo={(id) => void run(id, async () => { await careApi.undo(id); return t("care.repair.undone"); })}
              onCopy={(issue) => void copy(issue)} onDeepCheck={() => void load(true)} />
          </>
        )}
      </div>
    </dialog>
  );
}
