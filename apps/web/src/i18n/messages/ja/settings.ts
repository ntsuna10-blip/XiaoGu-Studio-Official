/** Japanese settings text (Beta, not yet reviewed by a native speaker).
 * Added for XiaoGu Studio; based on OpenDirector (Apache-2.0). */
import type { MessageEntry, MessageKey } from "../../types.ts";

export const settings = {
  "settings.folderUnavailable": "選択したフォルダーを利用できません",
  "settings.folderRecovery": "ドライブを再接続するか権限を確認してから再起動してください。別のフォルダーを選ぶか、選択を解除して再起動し、環境変数または既定のフォルダーを使うこともできます。既存のファイルはそのまま残ります。",
  "settings.folderCleared": "選択を更新しました。続けるには再起動してください。",
  "settings.folderConflict": "選択を更新できませんでした。再起動してフォルダーと権限を確認してください。",
  "settings.workspaceHint": "プロジェクト、素材、プロジェクトデータがここに保存されます。推論環境は既定で .opendirector/local-inference サブフォルダーに置かれます。信頼できるプライベートなフォルダーを選んでください。切り替えると現在のプロジェクトを保存し、プロジェクト一覧を更新します。アプリの設定や認証情報はそのまま残ります。",
  "settings.storageExplain": "キャッシュを変更するには「ローカルモデルのフォルダー」を選んでください。「プロジェクトデータのフォルダー」を変更すると、プロジェクト一覧と既定の推論環境が切り替わります。空き容量は自動で再確認されます。既存のファイルはそのまま残ります。",
  "settings.hfHomeHint": "ホームフォルダーを指定すると、重みキャッシュはその hub サブフォルダーに置かれます。選択を解除すると環境変数または既定値を使います。サインイン情報のためにプライベートなフォルダーを選んでください。",
  "settings.folderEnv": "環境変数 {variable}",
  "settings.hfCache": "重みキャッシュ · {path}（{source}）",
  "settings.hfCacheNext": "再起動後の重みキャッシュ · {path}（{source}）",
  "settings.watermarkHint": "モデルが生成するコンテンツの目に見える透かしを非表示にします。今後の生成にのみ適用され、既存の素材の見た目は変わりません。",
  "settings.watermarkOff": "現在：透かしあり",
  "settings.generatedVideoLimit": "生成動画の保存上限",
  "settings.generatedVideoLimitHint": "vLLM-Omni および FastH3-Omni の元 MP4 結果に適用されます。結果サイズの約3倍の空きディスク容量を確保してください。",
  "settings.generatedVideoLimitSize": "{limit} MiB",
  "settings.generatedVideoLimitReceived": "少なくとも {bytes} バイトを受信し、保存上限の {limit} MiB を超えました。合計サイズは不明です。「一般」設定で上限を引き上げてから、再生成せずに元の作業を再開してください。",
  "settings.generatedVideoLimitLegacy": "生成された動画が保存上限の {limit} MiB を超えています。「一般」設定で上限を引き上げてから、再生成せずに元の作業を再開してください。",
  "settings.generatedVideoLimitFailure": "結果は約 {size} MiB（{bytes} バイト）で、保存上限の {limit} MiB を超えています。「一般」設定で上限を引き上げてから、再生成せずにこの作業を再開してください。",
  "settings.saveFailed": "設定の変更を確認できませんでした：{reason}",
  "settings.readFailed": "一般設定を読み取れませんでした。",
  "settings.closeThemeError": "テーマの通知を閉じる",
  "settings.watermarkSaveFailed": "透かしの設定を確認できませんでした：{reason} 現在の状態を確認してから、もう一度お試しください。",
  "settings.themeSaveFailed": "テーマは適用されましたが、設定を保存できませんでした。再読み込み後に維持されない場合があります。",
} satisfies Partial<Record<MessageKey, MessageEntry>>;
