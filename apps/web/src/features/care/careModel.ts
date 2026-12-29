// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
/** Pure rules behind Status & Repair: what each issue says, which checks are real, which keys work where. */
import type { MessageKey } from "../../i18n/types.ts";

export type StopAction = "stop" | "cancel" | "halt";
export type RepairKind = "known_safe_reversible" | "blocked_human_or_guard" | "unknown_unverified";
export type RepairStatus = "verified_fixed" | "no_change" | "blocked" | "failed";

export interface StoppedItem {
  kind: string;
  id: string;
  projectId: string | null;
  title: string | null;
  outcome: "stopped" | "unconfirmed" | "finished";
  continuation: "exact" | "new_run" | "none";
}
export interface StopStatus {
  all: { action: string; at: string | null } | null;
  projects: Record<string, { action: string; at: string }>;
  unreadable: boolean;
  stopped: StoppedItem[];
  activity: Record<string, number>;
}
export interface CareIssue {
  id: string;
  kind: RepairKind;
  code: string;
  projectId: string | null;
  title: string | null;
  facts: Record<string, string | number | null | string[]>;
}
export interface RepairReceipt {
  id: string;
  issueId: string;
  code: string;
  at: string;
  status: RepairStatus;
  undoable: boolean;
  undone?: boolean;
  errorCode?: string | null;
}
export interface CareStatus {
  online?: { remaining: number };
  native?: {
    projectId: string;
    state: "receipt" | "unconfirmed" | "no_receipt" | "unlinked";
    promptId: string | null;
  };
  stop: StopStatus;
  issues: CareIssue[];
  receipts: RepairReceipt[];
  deep: boolean;
  version: string;
}

/** The hold that applies to this project, if any. An unreadable record holds everything. */
export function holdOf(stop: StopStatus | undefined, projectId: string | null) {
  if (!stop) return null;
  if (stop.unreadable) return { scope: "all" as const, action: "stop", unreadable: true };
  if (stop.all) return { scope: "all" as const, action: stop.all.action, unreadable: false };
  const own = projectId ? stop.projects[projectId] : undefined;
  return own ? { scope: "project" as const, action: own.action, unreadable: false } : null;
}

export const activityCount = (stop: StopStatus | undefined) =>
  Object.values(stop?.activity ?? {}).reduce((sum, count) => sum + count, 0);

export const safeIssues = (issues: readonly CareIssue[]) =>
  issues.filter((issue) => issue.kind === "known_safe_reversible");

export function issueText(
  issue: CareIssue,
  known: (key: string) => key is MessageKey,
): { title: MessageKey; detail?: MessageKey; params: Record<string, string | number> } {
  const title = `care.issue.${issue.code}`;
  const params: Record<string, string | number> = {};
  for (const [name, value] of Object.entries(issue.facts))
    if (typeof value === "string" || typeof value === "number") params[name] = value;
  if (typeof issue.facts.freeBytes === "number")
    params.size = (issue.facts.freeBytes / 1024 ** 3).toFixed(1);
  if (!known(title)) return { title: "care.issue.other", params };
  const detail = `${title}.detail`;
  return { title, detail: known(detail) ? detail : undefined, params };
}

export const PREFLIGHT_KEYS = [
  "conditions", "dependencies", "resources", "originals_safe", "av_timeline",
  "dedupe", "identity", "zero_cost", "rights", "owner_review",
] as const;
export type PreflightKey = (typeof PREFLIGHT_KEYS)[number];
export type PreflightState = "ok" | "blocked" | "unknown";

/** Only checks the program really ran can read as checked; the rest stay "not checked". */
export function preflight(status: CareStatus | undefined, projectId: string): Record<PreflightKey, PreflightState> {
  const result = Object.fromEntries(PREFLIGHT_KEYS.map((key) => [key, "unknown"])) as Record<PreflightKey, PreflightState>;
  if (!status) return result;
  const here = status.issues.filter((issue) => !issue.projectId || issue.projectId === projectId);
  const has = (...codes: string[]) => here.some((issue) => codes.includes(issue.code));
  result.conditions = holdOf(status.stop, projectId) ? "blocked" : "ok";
  result.dependencies = has("media_tools_missing", "media_tools_path") ? "blocked" : "ok";
  result.resources = has("disk_low") ? "blocked" : "ok";
  result.originals_safe = has("media_restorable", "media_no_copy") ? "blocked"
    : status.deep ? "ok" : "unknown"; // A quick scan compares size only, which is no proof of the bytes.
  result.av_timeline = has("clip_exceeds_source") ? "blocked" : "ok";
  return result;
}

export type SignoffState = "opened" | "reused" | "other_open";
export interface SignoffRequest {
  id: string;
  stage: string;
  about: string;
  state: "PENDING" | "APPROVE" | "AUTHORIZE" | "UNREADABLE";
  ready: boolean;
  at: number;
}
export interface SignoffList { linked: boolean; requests: SignoffRequest[] }
/** The page Windows Hello is registered for. Another address would not accept the owner's signature. */
export const SIGNOFF_URL = "http://localhost:47824/";

/** What waits for the owner. The app never picks one when there are several. */
export function signoffView(list: SignoffList) {
  const waiting = list.requests.filter((item) => item.state !== "APPROVE" && item.state !== "AUTHORIZE");
  const open = waiting.filter((item) => item.ready);
  return {
    waiting,
    authorized: list.requests.filter((item) => item.state === "AUTHORIZE" && item.ready),
    approved: list.requests.filter((item) => item.state === "APPROVE" && item.ready),
    only: open.length === 1 && waiting.length === 1 ? open[0] : null,
  };
}
export const signoffLanguage = (locale: string) => locale === "zh-TW" || locale === "zh-CN" ? locale : "en";

export const ONLINE_LIMIT = 100;
/** A whole number of uses the owner typed, or null when it is not one. */
export function onlineCount(text: string): number | null {
  const value = /^\d{1,3}$/.test(text.trim()) ? Number(text) : 0;
  return value >= 1 && value <= ONLINE_LIMIT ? value : null;
}

export type ReviewKey = "play" | "A" | "B" | 1 | 2 | 3 | 4 | 5;

/** Review keys belong to the review stage alone and never to typing, IME input or a modified key. */
export function reviewKey(event: {
  key: string; code?: string; ctrlKey?: boolean; metaKey?: boolean; altKey?: boolean; repeat?: boolean;
  isComposing?: boolean; editable?: boolean; button?: boolean;
}): ReviewKey | null {
  if (event.isComposing || event.ctrlKey || event.metaKey || event.altKey || event.repeat || event.editable) return null;
  if (event.code === "Space" || event.key === " ") return event.button ? null : "play";
  const key = event.key.toLowerCase();
  if (key === "a") return "A";
  if (key === "b") return "B";
  if (/^[1-5]$/.test(event.key)) return Number(event.key) as 1 | 2 | 3 | 4 | 5;
  return null;
}
