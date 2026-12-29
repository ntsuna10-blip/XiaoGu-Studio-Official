// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** Opens the owner's own sign-off page. This panel never approves and never sends. */
import { useEffect, useState } from "react";
import { errorMessage } from "../../backend/api.ts";
import { useI18n } from "../../i18n/I18nProvider.tsx";
import { careApi } from "./careApi.ts";
import { SIGNOFF_URL, signoffLanguage, signoffView, type SignoffList, type SignoffRequest, type SignoffState } from "./careModel.ts";

export function SignoffPanel({ projectId, disabled }: { projectId: string; disabled: boolean }) {
  const { t, locale } = useI18n();
  const [list, setList] = useState<SignoffList>();
  const [opening, setOpening] = useState<string | null>(null);
  const [result, setResult] = useState<{ state?: SignoffState; error?: string }>({});

  useEffect(() => {
    const abort = new AbortController();
    // The owner decides in another window, so look again when this one comes back.
    const load = () => careApi.signoffs(projectId, abort.signal).then(setList, (reason) => {
      if (!abort.signal.aborted) setResult({ error: errorMessage(reason) });
    });
    setList(undefined);
    setResult({});
    void load();
    window.addEventListener("focus", load);
    return () => { abort.abort(); window.removeEventListener("focus", load); };
  }, [projectId]);

  const open = async (item: SignoffRequest) => {
    setOpening(item.id);
    setResult({});
    try {
      const { state } = await careApi.openSignoff(projectId, item.id, signoffLanguage(locale));
      setResult({ state });
      if (state !== "other_open") window.open(SIGNOFF_URL, "_blank", "noopener");
    } catch (reason) {
      setResult({ error: errorMessage(reason) });
    } finally {
      setOpening(null);
    }
  };
  const view = list && signoffView(list);
  const row = (item: SignoffRequest) => (
    <div className="xg-sov-row" key={item.id}>
      <span>{[item.stage, item.about].filter(Boolean).join(" · ") || item.id.slice(0, 8)}
        <small className="xg-care-muted"> {new Date(item.at).toLocaleString(locale)}</small></span>
      {item.ready ? (
        <button type="button" className={view?.only === item ? "xg-btn-primary" : "xg-btn-secondary"}
          disabled={disabled || opening !== null} onClick={() => void open(item)}>
          {t(opening === item.id ? "care.signoff.opening"
            : (item.state === "APPROVE" || item.state === "AUTHORIZE") ? "care.signoff.view" : "care.signoff.open")}
        </button>
      ) : <span className="xg-care-muted">{t(item.state === "UNREADABLE" ? "care.signoff.unreadable" : "care.signoff.film")}</span>}
    </div>
  );
  return (
    <section className="xg-sov-panel" aria-labelledby="xg-signoff-title">
      <div className="xg-sov-row">
        <div className="xg-care-inline">
          <strong id="xg-signoff-title">{t("care.signoff")}</strong>
          {!view ? !result.error && <span className="xg-care-muted">{t("care.signoff.loading")}</span>
            : !list.linked ? <span className="xg-care-muted">{t("care.signoff.unlinked")}</span>
            : !view.waiting.length && <span className="xg-care-muted">{t("care.signoff.none")}</span>}
        </div>
      </div>
      {view?.waiting.map(row)}
      {!!view?.authorized.length && <details>
        <summary>{t("care.signoff.authorized", { count: view.authorized.length })}</summary>
        {view.authorized.map(row)}
      </details>}
      {!!view?.approved.length && <details>
        <summary>{t("care.signoff.approved", { count: view.approved.length })}</summary>
        {view.approved.map(row)}
      </details>}
      {result.error && <p className="xg-care-alert" data-tone="failed" role="alert">{result.error}</p>}
      {result.state && <p className="xg-care-note" role="status">
        {t(result.state === "other_open" ? "care.signoff.other" : "care.signoff.opened")}{" "}
        <a href={SIGNOFF_URL} target="_blank" rel="noreferrer">{t("care.signoff.again")}</a>
      </p>}
      {list?.linked && <p className="xg-care-note">{t("care.signoff.note")}</p>}
    </section>
  );
}
