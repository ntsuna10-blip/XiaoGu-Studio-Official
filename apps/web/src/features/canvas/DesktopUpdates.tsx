// XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
import { useT } from "../../i18n/I18nProvider";

export function UpdatePanel({ onClose }: { onClose: () => void }) {
  const t = useT();
  return <section className="cw-settings-fields">
    <h3>{t("app.title")}</h3>
    <p>{t("xiaogu.about")}</p>
    <p>{t("xiaogu.offlineUpdates")}</p>
    <button type="button" onClick={onClose}>{t("common.close")}</button>
  </section>;
}
