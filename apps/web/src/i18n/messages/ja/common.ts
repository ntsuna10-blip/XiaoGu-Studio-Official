/** Japanese common text (Beta, not yet reviewed by a native speaker).
 * Added for XiaoGu Studio; based on OpenDirector (Apache-2.0). */
import type { MessageEntry, MessageKey } from "../../types.ts";

export const common = {
  "xiaogu.about": "© 2026 XiaoGu Studio contributors。GPL-3.0-or-later の自由ソフトウェアで、無保証です。このライセンスのもとで使用、変更、共有、販売できます。作成した作品はあなたのものです。ライセンス本文はアプリのフォルダー内 resources/licenses にあります。OpenDirector v0.1.10 に基づく · OpenDirector コントリビューター · Apache-2.0",
  "xiaogu.offlineUpdates": "この版では自動更新を行いません。",
  "xiaogu.createFailed": "プロジェクトを開けませんでした。プロジェクト一覧を確認してから、もう一度お試しください。",
  "xiaogu.product": "XiaoGu Studio",
  "app.description": "素材の整理、画像の編集、タイムラインの組み立て、シーンのプレビューを行うローカル制作キャンバスです。",
  "common.languageHint": "アプリの表示言語を選択します",
  "common.chinese": "中文",
  "common.english": "English",
  "common.englishShort": "EN",
  "common.themeHint": "ライトテーマまたはダークテーマを選択します",
  "common.error.retry": "操作が完了しませんでした。もう一度お試しください。",
  "common.error.network": "ローカルサービスに接続できません。scripts/opendirector.py で OpenDirector を起動してください。",
  "common.error.localRequest": "ローカルサービスへのリクエストに失敗しました（{status}）。OpenDirector を起動したターミナルを確認してください。",
  "common.error.saveUnconfirmed": "保存を確認できませんでした：{reason} 現在の状態を確認してから、もう一度お試しください。",
  "common.count.nodes": {
    one: "ノード {count} 個",
    other: "ノード {count} 個",
  },
  "common.count.items": {
    one: "{count} 件",
    other: "{count} 件",
  },
  "common.count.results": {
    one: "結果 {count} 件",
    other: "結果 {count} 件",
  },
  "common.count.images": {
    one: "画像 {count} 枚",
    other: "画像 {count} 枚",
  },
  "common.count.videos": {
    one: "動画 {count} 本",
    other: "動画 {count} 本",
  },
  "common.count.seconds": {
    one: "{count} 秒",
    other: "{count} 秒",
  },
} satisfies Partial<Record<MessageKey, MessageEntry>>;
