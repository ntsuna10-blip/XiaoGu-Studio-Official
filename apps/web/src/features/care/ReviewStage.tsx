// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** Two versions of one shot at original speed, with sound. Adapted from the finished XiaoGu A/B stage. */
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { errorMessage } from "../../backend/api.ts";
import { creationClient } from "../../backend/creationClient.ts";
import { useT } from "../../i18n/I18nProvider.tsx";
import { reviewKey } from "./careModel.ts";
import { SvgIcon } from "./SvgIcon";

export interface Take { id: string; name: string }

export function ReviewStage({ projectId, current, candidates, canAdopt, onAdopt }: {
  projectId: string;
  current: Take;
  candidates: readonly Take[];
  canAdopt: boolean;
  onAdopt: (assetId: string) => void;
}) {
  const t = useT();
  const videos = { A: useRef<HTMLVideoElement>(null), B: useRef<HTMLVideoElement>(null) };
  const [candidate, setCandidate] = useState(candidates[0]?.id ?? "");
  const [active, setActive] = useState<"A" | "B">("A");
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [sources, setSources] = useState<{ A: string; B: string } | null>(null);
  const [error, setError] = useState("");
  const chosen = candidates.find((take) => take.id === candidate);

  useEffect(() => {
    if (!candidate) return;
    const abort = new AbortController();
    setSources(null);
    setPlaying(false);
    setError("");
    const client = creationClient(projectId);
    Promise.all([current.id, candidate].map((id) => client.mediaUrl(id, { signal: abort.signal })))
      .then(([A, B]) => !abort.signal.aborted && setSources({ A, B }))
      .catch((reason) => !abort.signal.aborted && setError(errorMessage(reason)));
    return () => abort.abort();
  }, [projectId, current.id, candidate]);

  // Both stay at 1.0x; only the visible one is heard.
  useEffect(() => {
    for (const side of ["A", "B"] as const) {
      const video = videos[side].current;
      if (!video) continue;
      video.playbackRate = 1;
      video.muted = side !== active;
    }
  }, [active, sources]);

  const align = () => {
    const from = videos[active].current, to = videos[active === "A" ? "B" : "A"].current;
    // Seeking a playing video costs more than a frame or two, so only a real drift is corrected.
    if (from && to && Math.abs(from.currentTime - to.currentTime) > (playing ? .1 : .02)) to.currentTime = from.currentTime;
  };
  const toggle = () => {
    const both = [videos.A.current, videos.B.current];
    if (!sources || both.some((video) => !video)) return;
    if (playing) both.forEach((video) => video!.pause());
    else {
      align();
      both.forEach((video) => void video!.play().catch((reason) => setError(errorMessage(reason))));
    }
    setPlaying(!playing);
  };
  const show = (side: "A" | "B") => {
    if (side === active) return;
    align();
    setActive(side);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const target = event.target as HTMLElement;
    const key = reviewKey({
      key: event.key, code: event.code, ctrlKey: event.ctrlKey, metaKey: event.metaKey, altKey: event.altKey,
      repeat: event.repeat, isComposing: event.nativeEvent.isComposing,
      editable: Boolean(target.closest("input,textarea,select,[contenteditable=true]")),
      button: Boolean(target.closest("button,a,summary")),
    });
    if (key === null) return;
    event.preventDefault();
    event.stopPropagation();
    if (key === "play") toggle();
    else if (key === "A" || key === "B") show(key);
    else if (candidates[key - 1]) {
      setCandidate(candidates[key - 1].id);
      setActive("B");
    }
  };

  return (
    <section className="xg-ab-stage" aria-label={t("care.review")} tabIndex={0} onKeyDown={onKeyDown}>
      <div className="xg-ab-viewport">
        {sources ? (["A", "B"] as const).map((side) => (
          <video key={`${side}:${sources[side]}`} ref={videos[side]} src={sources[side]} playsInline preload="auto"
            aria-hidden={side !== active} style={{ opacity: side === active ? 1 : 0 }}
            onTimeUpdate={(event) => side === active && setTime(event.currentTarget.currentTime)}
            onEnded={() => side === active && setPlaying(false)} />
        )) : <span className="xg-care-stage-message" role="status">{error || t("care.review.loading")}</span>}
      </div>
      <div className="xg-ab-controls">
        <div className="xg-care-inline">
          <button type="button" className="xg-btn-secondary" disabled={!sources} onClick={toggle}>{t(playing ? "care.review.pause" : "care.review.play")}</button>
          <span className="xg-ab-1x-lock"><SvgIcon id="xg-audio-1x" size={12} />{t("care.review.lock")}</span>
          <span className="xg-ab-timecode">{time.toFixed(2)}s</span>
        </div>
        <div className="xg-care-inline">
          <button type="button" className={active === "A" ? "xg-btn-primary" : "xg-btn-secondary"} aria-pressed={active === "A"} onClick={() => show("A")}>
            {t("care.review.current")}
          </button>
          <button type="button" className={active === "B" ? "xg-btn-primary" : "xg-btn-secondary"} aria-pressed={active === "B"} onClick={() => show("B")}>
            {t("care.review.candidate", { name: chosen?.name ?? "" })}
          </button>
          {candidates.length > 1 && (
            <select aria-label={t("care.review.choose")} value={candidate} onChange={(event) => setCandidate(event.target.value)}>
              {candidates.map((take, index) => <option key={take.id} value={take.id}>{index + 1}. {take.name}</option>)}
            </select>
          )}
        </div>
        <button type="button" className="xg-btn-secondary" title={t("care.review.adoptHint")} disabled={!canAdopt || !chosen || !sources}
          onClick={() => chosen && onAdopt(chosen.id)}>{t("care.review.adopt")}</button>
      </div>
      {error && sources && <p className="xg-care-note" role="alert">{error}</p>}
      <p className="xg-care-note">{t("care.review.hint")}</p>
    </section>
  );
}
