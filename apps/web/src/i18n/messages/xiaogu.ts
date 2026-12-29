// XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
import type { MessageEntry, MessageKey, Locale } from "../types.ts";
import { traditional } from "./zh-TW/catalog.ts";
import { care as jaCare } from "./ja/care.ts";
import { workspace as jaWorkspace } from "./ja/workspace.ts";
import { api as jaApi } from "./ja/api.ts";
import { assistant as jaAssistant } from "./ja/assistant.ts";
import { assistantQuestion as jaAssistantQuestion } from "./ja/assistantQuestion.ts";
import { availability as jaAvailability } from "./ja/availability.ts";
import { canvas as jaCanvas } from "./ja/canvas.ts";
import { canvasNodes as jaCanvasNodes } from "./ja/canvasNodes.ts";
import { canvasShell as jaCanvasShell } from "./ja/canvasShell.ts";
import { canvasWorkspace as jaCanvasWorkspace } from "./ja/canvasWorkspace.ts";
import { careMore as jaCareMore } from "./ja/careMore.ts";
import { common as jaCommon } from "./ja/common.ts";
import { editors as jaEditors } from "./ja/editors.ts";
import { errors as jaErrors } from "./ja/errors.ts";
import { firstRun as jaFirstRun } from "./ja/firstRun.ts";
import { generation as jaGeneration } from "./ja/generation.ts";
import { library as jaLibrary } from "./ja/library.ts";
import { localModels as jaLocalModels } from "./ja/localModels.ts";
import { modelSetup as jaModelSetup } from "./ja/modelSetup.ts";
import { models as jaModels } from "./ja/models.ts";
import { motion as jaMotion } from "./ja/motion.ts";
import { screenplay as jaScreenplay } from "./ja/screenplay.ts";
import { settings as jaSettings } from "./ja/settings.ts";
import { timeline as jaTimeline } from "./ja/timeline.ts";
import { tools as jaTools } from "./ja/tools.ts";
import { trace as jaTrace } from "./ja/trace.ts";
import { updates as jaUpdates } from "./ja/updates.ts";
import { voiceLibrary as jaVoiceLibrary } from "./ja/voiceLibrary.ts";
import { workshop as jaWorkshop } from "./ja/workshop.ts";
import { workspaceModes as jaWorkspaceModes } from "./ja/workspaceModes.ts";
import { care as koCare } from "./ko/care.ts";
import { workspace as koWorkspace } from "./ko/workspace.ts";

type Translation = Partial<Record<MessageKey, MessageEntry>>;
export const uiNames: Record<Locale, string> = {
  "en-US": "English", "zh-TW": "繁體中文（臺灣）", "zh-CN": "简体中文", ja: "日本語 (Beta)", ko: "한국어 (Beta)",
};
export const sourceLanguages = [
  ["en", "English"], ["zh-TW", "台灣華語"], ["zh-CN", "简体中文"], ["ja", "日本語"], ["ko", "한국어"],
  ["ar", "العربية"], ["he", "עברית"], ["es", "Español"], ["fr", "Français"], ["de", "Deutsch"],
] as const;
export function defaultSourceLanguage(locale: Locale): string {
  return locale === "en-US" ? "en" : locale;
}
export const zhTW = {
  ...traditional,
  "care.signoff.unlinked": "這裡還沒接上。請用已啟用本機連接器的桌面程式開啟專案，或用桌面上的簽核捷徑。",
  "care.signoff.none": "沒有等你簽核的項目",
  "care.signoff.view": "查看",
  "care.signoff.approved": "已核准（{count}）",
  "care.signoff.other": "另一個項目的簽核頁還開著。請先完成或關閉它，再開這一個。",
  "care.signoff.again": "再開一次簽核頁",
  "care.signoff.unreadable": "這個項目讀不出來，或檔案已變動。",
  "care.signoff.note": "開啟簽核頁不會核准，也不會送件。",
  "care.online.note": "費用未知，請先到服務商查價。每個工作用掉一次；素材工具跑一次也只算一次，但可能多次呼叫服務。租用的 GPU 和其他電腦都算線上。助手對話、透過已登入助手生成的內容、提示詞優化和角色分析不計入。",
  "care.online.refused": "未送出：線上生成沒有剩餘次數。請在「狀態與修復」設定次數，再繼續這個工作。",
  "care.repair.code": "代碼",
  "workspaceModes.receiptHint": "選擇原始生成收據（.json），匯入候選素材或補回遺失的原檔。不會送出任務或變更剪輯。",
  "workspaceModes.restored": "已補回原檔，可在「狀態與修復」中復原。",
  "care.native.title": "原生任務與素材回收",
  "care.native.no_receipt": "尚無這次請求的本機收據，送件狀態待確認。",
  "care.native.attach": "停止或取消時一併處理這筆任務",
  "care.native.budget": "尚未確認 GPU 與費用授權，此處不啟動生成。",
  "app.title": "小咕製片", "xiaogu.product": "小咕製片",
  "xiaogu.about": "© 2026 XiaoGu Studio contributors。本程式是採用 GPL-3.0-or-later 的自由軟體，不附任何擔保；你可以依該授權使用、修改、分享和販售。你的創作成果屬於你。授權全文在程式資料夾的 resources/licenses。以 OpenDirector v0.1.10 為基礎 · OpenDirector 貢獻者 · Apache-2.0",
  "xiaogu.offlineUpdates": "這個版本不會自動更新。",
  "xiaogu.sourceLanguage": "原始創作語言",
  "xiaogu.sourceHint": "用於新創作。介面、角色聲音與發行語言各自設定。",
  "xiaogu.createFailed": "無法開啟專案，請先檢查專案清單。",
  "xiaogu.previewExport": "匯出預覽",
  "common.language": "介面語言", "common.languageHint": "只變更介面顯示，不會重寫作品。",
  "common.close": "關閉", "common.cancel": "取消", "common.delete": "刪除", "canvas.project.deleteAction": "刪除專案",
  "canvas.project.createTitle": "建立新專案", "canvas.project.createSubmit": "建立",
  "canvas.project.nameLabel": "專案名稱", "canvas.project.defaultName": "未命名專案",
} satisfies Translation;
export const ja = {
  ...jaApi,
  ...jaAssistant,
  ...jaAssistantQuestion,
  ...jaAvailability,
  ...jaCanvas,
  ...jaCanvasNodes,
  ...jaCanvasShell,
  ...jaCanvasWorkspace,
  ...jaCareMore,
  ...jaCommon,
  ...jaEditors,
  ...jaErrors,
  ...jaFirstRun,
  ...jaGeneration,
  ...jaLibrary,
  ...jaLocalModels,
  ...jaModelSetup,
  ...jaModels,
  ...jaMotion,
  ...jaScreenplay,
  ...jaSettings,
  ...jaTimeline,
  ...jaTools,
  ...jaTrace,
  ...jaUpdates,
  ...jaVoiceLibrary,
  ...jaWorkshop,
  ...jaWorkspaceModes,
  ...jaWorkspace,
  ...jaCare,
  "app.title": "XiaoGu Studio", "common.language": "表示言語", "common.close": "閉じる",
  "common.cancel": "キャンセル", "common.delete": "削除", "canvas.project.deleteAction": "プロジェクトを削除", "canvas.project.createTitle": "新規プロジェクト",
  "canvas.project.nameLabel": "プロジェクト名", "canvas.project.createSubmit": "作成",
  "xiaogu.sourceLanguage": "作品の原語", "xiaogu.sourceHint": "表示・音声・配信の言語とは別に設定します。",
  "xiaogu.previewExport": "プレビューを書き出す",
} satisfies Translation;
export const ko = {
  ...koWorkspace,
  ...koCare,
  "app.title": "XiaoGu Studio", "common.language": "표시 언어", "common.close": "닫기",
  "common.cancel": "취소", "common.delete": "삭제", "canvas.project.deleteAction": "프로젝트 삭제", "canvas.project.createTitle": "새 프로젝트",
  "canvas.project.nameLabel": "프로젝트 이름", "canvas.project.createSubmit": "만들기",
  "xiaogu.sourceLanguage": "작품의 원어", "xiaogu.sourceHint": "화면, 음성, 배포 언어와 별도로 설정합니다.",
  "xiaogu.previewExport": "미리보기 내보내기",
} satisfies Translation;
