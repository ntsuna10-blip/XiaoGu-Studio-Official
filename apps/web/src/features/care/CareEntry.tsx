// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** The single top-bar entry. It polls the small stop state only while the page is visible. */
import { useEffect, useState } from "react";
import { useT } from "../../i18n/I18nProvider.tsx";
import { TooltipButton } from "../canvas/TooltipButton";
import { careApi } from "./careApi.ts";
import { holdOf, type StopStatus } from "./careModel.ts";
import { SvgIcon } from "./SvgIcon";

const REFRESH_MS = 15_000;

export function CareEntry({ projectId, open, onOpen }: { projectId: string; open: boolean; onOpen: () => void }) {
  const t = useT();
  const [stop, setStop] = useState<StopStatus>();
  useEffect(() => {
    const abort = new AbortController();
    const read = () => {
      if (document.hidden) return;
      void careApi.stopState(abort.signal).then((value) => !abort.signal.aborted && setStop(value.stop)).catch(() => {});
    };
    read();
    const timer = setInterval(read, REFRESH_MS);
    return () => {
      abort.abort();
      clearInterval(timer);
    };
  }, [open]);
  const held = holdOf(stop, projectId) !== null;
  const label = t(held ? "care.openStopped" : "care.open");
  return (
    <span className="xg-care-entry" data-held={held}>
      <TooltipButton className="cw-icon-button" data-testid="care-entry" aria-label={label} label={label} tooltipSide="bottom" aria-pressed={open} onClick={onOpen}>
        <SvgIcon id={held ? "xg-status-unknown-hold" : "xg-gate-5-adopt"} size={18} />
      </TooltipButton>
    </span>
  );
}
