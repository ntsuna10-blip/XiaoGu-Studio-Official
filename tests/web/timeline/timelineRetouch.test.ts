// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
import assert from "node:assert/strict";
import { test } from "node:test";
import type { CanvasResource, TimelineData } from "../../../apps/web/src/features/providers/model.ts";
import { exportSubtitles, importSubtitles, replaceTimelineClip } from "../../../apps/web/src/features/timeline/timelineRetouch.ts";
import { syncTimelineMedia, timelineSegments } from "../../../apps/web/src/features/timeline/timeline.ts";
import { removeTimelineText, updateTimelineText } from "../../../apps/web/src/features/timeline/timelineText.ts";

const media = (id: string, kind: "image" | "video" | "audio", durationSeconds?: number): CanvasResource =>
  ({ id, kind, title: id, src: `/media/${id}`, durationSeconds }) as CanvasResource;
const clip = (id: string, resource: CanvasResource, inPoint: number, outPoint: number, extra = {}) =>
  ({ id, resource, inPoint, outPoint, speed: 1, volume: 0.8, muted: false, ...extra });
const film = (): TimelineData => ({
  fps: 24, width: 1280, height: 720,
  tracks: [
    { id: "v", kind: "visual", title: "", muted: false, clips: [
      clip("a", media("va", "video", 10), 2, 5), clip("b", media("vb", "video", 10), 1, 5), clip("still", media("img", "image"), 0, 3)] },
    { id: "l1", kind: "audio", title: "", muted: false, clips: [clip("line1", media("l1", "audio", 2.4), 0, 2.4, { start: 1.5 })] },
    { id: "l2", kind: "audio", title: "", muted: true, clips: [clip("line2", media("l2", "audio", 3), 0, 3, { start: 6 })] },
  ],
} as TimelineData);
const font = { id: "noto", title: "Noto", src: "/fonts/a.otf", mimeType: "font/otf" };
const SRT = "\ufeff1\r\n00:00:01,500 --> 00:00:03,900\r\n<i>第一句</i>\r\n\r\n2\r\n00:00:06,000 --> 00:00:08,250\r\nSecond\r\nline\r\n";

test("subtitles become editable text and return to the same SRT", () => {
  const before = film();
  const { timeline, added } = importSubtitles(before, SRT, font);
  assert.equal(added, 2);
  assert.deepEqual(timeline.tracks, before.tracks);
  assert.deepEqual(timeline.overlays!.map((o) => [o.start, o.end, o.text]), [[1.5, 3.9, "第一句"], [6, 8.25, "Second\nline"]]);
  assert.equal(exportSubtitles(timeline), "1\n00:00:01,500 --> 00:00:03,900\n第一句\n\n2\n00:00:06,000 --> 00:00:08,250\nSecond\nline\n");
  // The same file again adds nothing; a reworded line stays reworded.
  assert.equal(importSubtitles(timeline, SRT, font).added, 0);
  const [first, second] = timeline.overlays!;
  const edited = removeTimelineText(updateTimelineText(timeline, first.id, { text: "改過", start: 1.75 }), second.id);
  assert.match(exportSubtitles(edited), /00:00:01,750 --> 00:00:03,900\n改過/);
  assert.equal(importSubtitles(film(), exportSubtitles(edited), font).timeline.overlays![0].text, "改過");
});

test("a file without cues or with a cue below one frame is refused", () => {
  assert.throws(() => importSubtitles(film(), "hello", font));
  assert.throws(() => importSubtitles(film(), "1\n00:00:01,001 --> 00:00:01,002\nx\n", font));
});

test("a new take fills the same slot and moves nothing else", () => {
  const before = film(), times = (t: TimelineData) => timelineSegments(t).map((s) => [s.clip.id, s.start, s.end]);
  const same = replaceTimelineClip(before, "a", media("take2", "video", 5));
  assert.deepEqual(times(same), times(before));
  assert.deepEqual([same.tracks[0].clips[0].inPoint, same.tracks[0].clips[0].outPoint, same.tracks[0].clips[0].volume], [2, 5, 0.8]);
  // A take cut to the slot starts at its own first frame.
  const cut = replaceTimelineClip(before, "b", media("take3", "video", 4));
  assert.equal(cut.tracks[0].clips[1].inPoint, 0);
  assert.deepEqual(times(cut), times(before));
  assert.deepEqual(times(replaceTimelineClip(before, "still", media("moving", "video", 3))), times(before));
  assert.deepEqual(times(replaceTimelineClip(before, "a", media("pic", "image"))), times(before));
  const line = replaceTimelineClip(before, "line1", media("newline", "audio", 2.4));
  assert.equal(line.tracks[1].clips[0].start, 1.5);
  assert.deepEqual(line.tracks[2], before.tracks[2]);
  assert.deepEqual(before, film());
});

test("a take that is too short or of another kind is refused", () => {
  assert.throws(() => replaceTimelineClip(film(), "b", media("short", "video", 3)), /4/);
  assert.throws(() => replaceTimelineClip(film(), "line1", media("v", "video", 9)));
  assert.throws(() => replaceTimelineClip(film(), "a", media("s", "audio", 9)));
});

test("a single import deduplicates exact cues, keeping simultaneous distinct lines", () => {
  const first = SRT.trim().split("\r\n\r\n")[0];
  const result = importSubtitles(film(), [first, first, first.replace("第一句", "別句")].join("\n\n"), font);
  assert.deepEqual(result.timeline.overlays?.map(cue => cue.text), ["第一句", "別句"]);
});

test("a sub-frame or single-sample shortfall cannot change timeline timing", () => {
  const t = film();
  assert.throws(() => replaceTimelineClip(t, "b", media("missing", "video", 3.99)), /3\.99/);
  assert.throws(() => replaceTimelineClip(t, "line1", media("one", "audio", 2.4 - 1 / 48000)), /2\.399979/);
  assert.deepEqual(t, film());
});


test("an exact visual cut selects the next frame without snapping audio samples or subframe edits", () => {
  const t = film();
  const sample = 1 / 44100;
  const [v, a] = t.tracks;
  const slot = (id: string, seconds: number) => ({ ...v.clips[0], id, inPoint: 0, outPoint: seconds });
  const timeline = { ...t, tracks: [
    { ...v, clips: [slot("a", 3 / 24), slot("b", 5 / 24), slot("c", 1 + sample)] },
    { ...a, clips: [{ ...a.clips[0], start: 8 / 24 + sample }] },
  ] };
  const segments = timelineSegments(timeline);
  const cut = 8 / 24;
  assert.equal(segments.find(s => s.start <= cut && cut < s.end)?.clip.id, "c");
  assert.equal(segments[1].end, segments[2].start);
  assert.equal(segments[2].end, cut + (1 + sample));
  assert.equal(segments[3].start, cut + sample);
});

test("a paused one-frame seek uses source time even inside normal playback tolerance", () => {
  const [segment] = timelineSegments(film());
  const media = { currentTime: segment.clip.inPoint };
  syncTimelineMedia(media, segment, segment.start + 1 / 24, true);
  assert.equal(media.currentTime, segment.clip.inPoint);
  syncTimelineMedia(media, segment, segment.start + 1 / 24);
  assert.equal(media.currentTime, segment.clip.inPoint + 1 / 24);
  syncTimelineMedia(media, segment, segment.start);
  assert.equal(media.currentTime, segment.clip.inPoint);
});
