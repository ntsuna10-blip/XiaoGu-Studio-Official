// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** Subtitles as editable text, and one clip swapped for a new take without moving anything else. */
import { copyResource, timelineError } from "../canvas/dataBoundary.ts";
import { parseSrt, type SubtitleCue } from "../canvas/subtitles.ts";
import type {
  CanvasResource,
  TimelineData,
  TimelineTextOverlayView,
} from "../providers/model.ts";
import { tNow } from "../../i18n/messages.ts";
import { retainTimelineAsset } from "./timeline.ts";
import { timelineTextFrameRange, validTimelineText } from "./timelineText.ts";

const plain = (text: string) =>
  text.replace(/<\/?(?:[ibu]|font)(?:\s[^>]*)?>/gi, "").replace(/\{\\[^}]*\}/g, "").trim();

type TimelineFont = NonNullable<TimelineData["fonts"]>[number];

/** Each cue becomes one text entry that can be moved, retimed and reworded. A cue that is already there is not added twice. */
export function importSubtitles(
  timeline: TimelineData,
  source: string,
  defaultFont: TimelineFont,
): { timeline: TimelineData; added: number } {
  const key = (cue: SubtitleCue) =>
    JSON.stringify([cue.start.toFixed(3), cue.end.toFixed(3), cue.text]);
  const known = new Set((timeline.overlays ?? []).map(key));
  const parsed = parseSrt(source)
    .map((cue) => ({ ...cue, text: plain(cue.text) }))
    .filter((cue) => cue.text);
  if (!parsed.length) throw new Error(tNow("errors.timeline.subtitleEmpty"));
  const cues = parsed.filter((cue) => {
    const identity = key(cue);
    if (known.has(identity)) return false;
    known.add(identity);
    return true;
  });
  if (!cues.length) return { timeline, added: 0 };
  const fonts = timeline.fonts?.length ? timeline.fonts : [defaultFont];
  const entries = cues.map(
    (cue): TimelineTextOverlayView => ({
      id: crypto.randomUUID(),
      text: cue.text,
      start: cue.start,
      end: cue.end,
      x: 0.1,
      y: 0.82,
      maxWidth: 0.8,
      fontId: fonts[0]!.id,
      style: {
        fontSize: Math.max(1, Math.min(512, Math.round(timeline.height * 0.05))),
        color: "#FFFFFF",
        align: "center",
        lineHeight: 1.2,
        stroke: { color: "#000000", width: Math.max(1, Math.min(32, Math.round(timeline.height / 360))) },
      },
    }),
  );
  for (const entry of entries) {
    try {
      timelineTextFrameRange(entry.start, entry.end, timeline.fps);
    } catch {
      throw new Error(tNow("errors.timeline.subtitleShort", { text: entry.text.slice(0, 40) }));
    }
  }
  const next = { ...timeline, fonts, overlays: [...(timeline.overlays ?? []), ...entries] };
  if (!validTimelineText(next)) throw new Error(tNow("errors.data.timelineShape"));
  return { timeline: next, added: entries.length };
}

function stamp(seconds: number): string {
  const total = Math.round(seconds * 1000);
  const part = (value: number, width: number) => String(value).padStart(width, "0");
  return `${part(Math.floor(total / 3_600_000), 2)}:${part(Math.floor(total / 60_000) % 60, 2)}:${part(Math.floor(total / 1000) % 60, 2)},${part(total % 1000, 3)}`;
}

/** Every text entry of the timeline in SubRip form, in time order. */
export function exportSubtitles(timeline: TimelineData): string {
  return [...(timeline.overlays ?? [])]
    .sort((a, b) => a.start - b.start || a.end - b.end)
    .map((entry, index) =>
      `${index + 1}\n${stamp(entry.start)} --> ${stamp(entry.end)}\n${entry.text.replace(/\r\n?/g, "\n").replace(/\n{2,}/g, "\n").trim()}\n`)
    .join("\n");
}

/** Put another take in the same slot. Position, length, speed, volume and every other clip stay as they are. */
export function replaceTimelineClip(
  timeline: TimelineData,
  clipId: string,
  resource: CanvasResource,
): TimelineData {
  const track = timeline.tracks.find((entry) => entry.clips.some((clip) => clip.id === clipId));
  const clip = track?.clips.find((entry) => entry.id === clipId);
  if (!track || !clip) throw new Error(tNow("errors.timeline.dropTarget"));
  if (!["image", "video", "audio"].includes(resource.kind) || (resource.kind === "audio") !== (track.kind === "audio"))
    throw new Error(tNow("errors.timeline.sameKind"));
  const span = clip.outPoint - clip.inPoint;
  let inPoint = clip.inPoint;
  if (resource.kind === "image" || clip.resource.kind === "image") inPoint = 0;
  // Pictures have no speed of their own, so the slot length is kept in timeline time.
  const speed = resource.kind === "image" ? 1 : clip.speed;
  const length = resource.kind === "image" ? span / clip.speed : span;
  if (resource.kind !== "image") {
    const available = resource.durationSeconds;
    if (available === undefined) throw new Error(tNow("errors.timeline.duration"));
    // Match TimelineClip.source_interval. Never shorten a slot, even by one audio sample.
    const slack = 1e-6;
    if (length > available + slack)
      throw new Error(tNow("errors.timeline.replaceShort", { need: String(+length.toFixed(6)), have: String(+available.toFixed(6)) }));
    if (inPoint + length > available + slack) inPoint = 0;
  }
  const outPoint = inPoint + length;
  const next = retainTimelineAsset(timeline, resource);
  const result = {
    ...next,
    tracks: next.tracks.map((entry) => ({
      ...entry,
      clips: entry.clips.map((item) => item.id === clipId
        ? { ...item, resource: copyResource(resource), inPoint, outPoint, speed } : item),
    })),
  };
  const error = timelineError(result);
  if (error) throw new Error(error);
  return result;
}
