// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
import { request } from "../../backend/api.ts";
import type { CareStatus, SignoffList, SignoffState, RepairReceipt, StopAction, StoppedItem, StopStatus } from "./careModel.ts";

const post = <T,>(path: string, body: unknown) =>
  request<T>(`/care${path}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });

export const careApi = {
  status: (deep = false, signal?: AbortSignal, projectId?: string) => request<CareStatus>(
    `/care?deep=${deep}${projectId ? `&project_id=${encodeURIComponent(projectId)}` : ""}`, { signal },
  ),
  stopState: (signal?: AbortSignal) => request<{ stop: StopStatus }>("/care?scan=false", { signal }),
  stop: (projectId: string | null, action: StopAction | "recheck" | "cancel_native" | "retry_native", native?: { projectId: string; promptId: string }) =>
    post<{ results: StoppedItem[] }>("/stop", { projectId, action, native }),
  resume: (projectId: string | null) => post<{ stopped: StoppedItem[] }>("/continue", { projectId }),
  allowOnline: (projectId: string, count: number) => post<{ remaining: number }>("/online", { projectId, count }),
  signoffs: (projectId: string, signal?: AbortSignal) =>
    request<SignoffList>(`/care/signoff?project_id=${encodeURIComponent(projectId)}`, { signal }),
  openSignoff: (projectId: string, requestId: string, language: "en" | "zh-TW" | "zh-CN") =>
    post<{ state: SignoffState }>("/signoff", { projectId, requestId, language }),
  repair: (issueIds: string[] | null) => post<{ receipts: RepairReceipt[] }>("/repair", { issueIds }),
  undo: (receiptId: string) => post<RepairReceipt>("/undo", { receiptId }),
  evidence: (issueId: string) => request<unknown>(`/care/evidence/${encodeURIComponent(issueId)}`),
};
