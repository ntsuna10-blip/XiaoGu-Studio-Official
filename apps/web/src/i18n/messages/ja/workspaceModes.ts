/** Japanese workspaceModes text (Beta, not yet reviewed by a native speaker).
 * Added for XiaoGu Studio; based on OpenDirector (Apache-2.0). */
import type { MessageEntry, MessageKey } from "../../types.ts";

export const workspaceModes = {
  "workspaceModes.preferenceFailed": "モードを切り替えましたが、このブラウザーでは設定を保存できませんでした。",
  "workspaceModes.retryOpenTimeline": "新しいタイムラインをもう一度開く",
} satisfies Partial<Record<MessageKey, MessageEntry>>;
