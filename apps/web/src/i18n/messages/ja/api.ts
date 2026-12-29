/** Japanese api text (Beta, not yet reviewed by a native speaker).
 * Added for XiaoGu Studio; based on OpenDirector (Apache-2.0). */
import type { MessageEntry, MessageKey } from "../../types.ts";

export const api = {
  "api.requestFailed": "ローカルサービスへのリクエストに失敗しました（{status}）。サービスを起動したターミナルを確認してください。",
  "api.networkError": "ローカルサービスに接続できません。scripts/opendirector.py で OpenDirector を起動してください。",
  "api.unknownError": "操作が完了しませんでした。もう一度お試しください。",
} satisfies Partial<Record<MessageKey, MessageEntry>>;
