/** Added for XiaoGu Studio; based on OpenDirector (Apache-2.0). */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { careApi } from "../../../apps/web/src/features/care/careApi.ts";
import {
  activityCount, holdOf, issueText, onlineCount, preflight, reviewKey, safeIssues, SIGNOFF_URL, signoffLanguage, signoffView,
  type CareIssue, type CareStatus, type SignoffRequest, type StopStatus,
} from "../../../apps/web/src/features/care/careModel.ts";
import { hasMessage } from "../../../apps/web/src/i18n/messages.ts";
import type { MessageKey } from "../../../apps/web/src/i18n/types.ts";

const idle: StopStatus = { all: null, projects: {}, unreadable: false, stopped: [], activity: { generations: 0 } };
const issue = (code: string, facts: CareIssue["facts"] = {}, projectId: string | null = "p1"): CareIssue =>
  ({ id: code, kind: "blocked_human_or_guard", code, projectId, title: null, facts });
const status = (issues: CareIssue[] = [], more: Partial<CareStatus> = {}): CareStatus =>
  ({ stop: idle, issues, receipts: [], deep: false, version: "0.1.10", ...more });
const known = (key: string): key is MessageKey => hasMessage(key);

test("every owner action is sent as JSON the local service accepts", async (t) => {
  const sent: { path: string; type: string | null; body: unknown }[] = [];
  t.mock.method(globalThis, "fetch", async (url: string, options: RequestInit) => {
    sent.push({ path: url, type: new Headers(options.headers).get("Content-Type"), body: JSON.parse(String(options.body)) });
    return new Response("{}", { status: 200, headers: { "Content-Type": "application/json" } });
  });
  await careApi.stop("p1", "stop");
  await careApi.resume(null);
  await careApi.repair(null);
  await careApi.undo("r1");
  await careApi.allowOnline("p1", 3);
  assert.deepEqual(sent.map((item) => item.type), Array(5).fill("application/json"));
  assert.deepEqual(sent.map((item) => item.body),
    [{ projectId: "p1", action: "stop" }, { projectId: null }, { issueIds: null }, { receiptId: "r1" }, { projectId: "p1", count: 3 }]);
});

test("a stop for everything outranks a project stop, and an unreadable record holds everything", () => {
  const own = { ...idle, projects: { p1: { action: "halt", at: "" } } };
  assert.equal(holdOf(undefined, "p1"), null);
  assert.equal(holdOf(idle, "p1"), null);
  assert.deepEqual(holdOf(own, "p1"), { scope: "project", action: "halt", unreadable: false });
  assert.equal(holdOf(own, "p2"), null);
  assert.equal(holdOf({ ...own, all: { action: "stop", at: null } }, "p1")?.scope, "all");
  assert.equal(holdOf({ ...idle, unreadable: true }, "p1")?.unreadable, true);
  assert.equal(activityCount({ ...idle, activity: { generations: 2, tools: 1 } }), 3);
});

test("one waiting sign-off is a single button, and several are left to the owner", () => {
  const item = (id: string, more: Partial<SignoffRequest> = {}): SignoffRequest =>
    ({ id, stage: "A10", about: "", state: "PENDING", ready: true, at: 1, ...more });
  const signed = item("s", { state: "APPROVE" });
  const written = item("w", { state: "AUTHORIZE" });
  assert.equal(signoffView({ linked: true, requests: [item("a"), signed, written] }).only?.id, "a");
  assert.equal(signoffView({ linked: true, requests: [item("a"), item("b")] }).only, null);
  assert.equal(signoffView({ linked: true, requests: [item("a"), item("film", { ready: false })] }).only, null);
  const done = signoffView({ linked: true, requests: [signed, written] });
  assert.deepEqual([done.waiting.length, done.approved.length, done.authorized.length, done.only], [0, 1, 1, null]);
  assert.deepEqual(["zh-TW", "zh-CN", "en-US", "ja", "ko"].map(signoffLanguage), ["zh-TW", "zh-CN", "en", "en", "en"]);
  const shell = readFileSync(new URL("../../../apps/desktop/src/main.mjs", import.meta.url), "utf8");
  assert.ok(shell.includes(`url === '${SIGNOFF_URL}'`), "the desktop shell opens exactly this page");
});

test("only checks that ran read as checked", () => {
  assert.ok(Object.values(preflight(undefined, "p1")).every((value) => value === "unknown"));
  const quick = preflight(status(), "p1");
  assert.equal(quick.originals_safe, "unknown", "a size check is no proof of the bytes");
  assert.equal(preflight(status([], { deep: true }), "p1").originals_safe, "ok");
  for (const key of ["dedupe", "identity", "zero_cost", "rights", "owner_review"] as const) assert.equal(quick[key], "unknown");
  assert.equal(preflight(status([issue("media_no_copy")], { deep: true }), "p1").originals_safe, "blocked");
  assert.equal(preflight(status([issue("clip_exceeds_source", {}, "other")]), "p1").av_timeline, "ok");
});

test("the allowance is a whole number and never says the cost is known", () => {
  assert.deepEqual(["1", " 20 ", "100"].map(onlineCount), [1, 20, 100]);
  for (const text of ["", "0", "-1", "1.5", "1e2", "101", "abc"]) assert.equal(onlineCount(text), null);
  assert.equal(preflight(status([], { online: { remaining: 0 } }), "p1").zero_cost, "unknown");
});

test("an unknown fault still has a sentence and never counts as safe to repair", () => {
  assert.equal(issueText(issue("brand_new_fault"), known).title, "care.issue.other");
  assert.equal(issueText(issue("disk_low", { freeBytes: 3 * 1024 ** 3 }), known).params.size, "3.0");
  assert.deepEqual(safeIssues([issue("disk_low"), { ...issue("pending_commit"), kind: "known_safe_reversible" }]).map((item) => item.code), ["pending_commit"]);
});

test("review keys stay out of typing, IME input and shortcuts", () => {
  assert.equal(reviewKey({ key: " ", code: "Space" }), "play");
  assert.equal(reviewKey({ key: " ", code: "Space", button: true }), null);
  assert.equal(reviewKey({ key: "b" }), "B");
  assert.equal(reviewKey({ key: "3" }), 3);
  for (const more of [{ isComposing: true }, { ctrlKey: true }, { metaKey: true }, { editable: true }, { repeat: true }])
    assert.equal(reviewKey({ key: "a", ...more }), null);
});

test("the added languages keep every placeholder of the text they translate", async () => {
  const { enUS } = await import("../../../apps/web/src/i18n/messages/en-US/index.ts");
  const { zhCN } = await import("../../../apps/web/src/i18n/messages/zh-CN/index.ts");
  const { zhTW, ja, ko } = await import("../../../apps/web/src/i18n/messages/xiaogu.ts");
  const slots = (value: unknown) => [...new Set(JSON.stringify(value).match(/\{\w+\}/g) ?? [])].sort();
  for (const [name, catalog] of Object.entries({ zhTW, ja, ko }))
    for (const [key, value] of Object.entries(catalog))
      assert.deepEqual(slots(value), slots((name === "zhTW" ? zhCN[key as MessageKey] : null) ?? enUS[key as MessageKey]), `${name} ${key}`);
});
