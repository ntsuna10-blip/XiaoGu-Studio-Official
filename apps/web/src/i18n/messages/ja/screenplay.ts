/** Japanese screenplay text (Beta, not yet reviewed by a native speaker).
 * Added for XiaoGu Studio; based on OpenDirector (Apache-2.0). */
import type { MessageEntry, MessageKey } from "../../types.ts";

export const screenplay = {
  "script.skillDescription": "出典付きのテキスト絵コンテをプレビューし、ショットリストや音響キューを確認したり、脚本の脚色・レビューを行ったりします。",
  "script.mode": "脚本",
  "script.scenes": {
    one: "{count} シーン",
    other: "{count} シーン",
  },
  "script.cast": {
    one: "登場人物 {count} 人",
    other: "登場人物 {count} 人",
  },
  "script.lines": {
    one: "せりふ {count} 行",
    other: "せりふ {count} 行",
  },
  "script.time": "せりふ約 {seconds} 秒",
  "script.estimate": "1秒あたり中国語3.5文字または英語2.5語として算出しています（間やト書きは含みません）。",
  "script.outline": "シーン一覧",
  "script.characters": "登場人物で絞り込む",
  "script.notes": "冒頭メモ・設定",
  "script.edit": "シーンを編集",
  "script.add": "シーンを追加",
  "script.empty": "脚本を書き始める",
  "script.help": "アシスタントに物語の脚色を依頼するか、シーンを追加して自分で書き始められます。既存の文章は最初のシーンの前に残ります。",
  "script.template": "## Scene {number} 室内 場所 – 昼\nCast: 役名\n△ 動作\n役名：せりふ",
  "script.example": "## Scene {number} 室内 駅の待合室 – 夜\nCast: エリン、アレックス\n△ エリンが最後の切符をテーブル越しに滑らせる。\nアレックス（静かに）：きみはどうするんだ？",
  "script.assistant": "脚本アシスタント",
  "script.assistantHint": "チャットで脚本タスクを選び、送信前に指示を編集できます。",
  "script.missing": "出演リストに記載されていない話者が含まれています：{names}",
  "script.noCast": "このシーンには出演リストがありません",
  "script.adapt": "脚本に脚色",
  "script.review": "脚本をレビュー",
  "script.versionChanged": "下書きに追加したあとで本文が変更されています。最新の保存版を使いますか？",
  "script.updateReference": "参照を更新して続ける",
  "script.adaptPrompt": "参照したテキストを撮影用の脚本に脚色してください。筋書き、人間関係、既存のせりふは維持してください。Markdown で「## Scene 1 室内 場所 – 夜」のように番号付きの見出しを使い、続けて「Cast: 役名」、「△ 動作」、「役名（口調）：せりふ」をそれぞれ別の行に書いてください。同じテキストノードに新バージョンを書き戻す前に参照バージョンを確認し、変更されていたりロックされていたりする場合は停止して説明してください。テキストのみを扱います。",
  "script.reviewPrompt": "参照した脚本をシーンごとにレビューし、人物の動機、せりふのテンポ、出演リスト、小道具、時間と場所の連続性を確認してください。具体的な行を引用してチャット内でのみ修正案を提案し、プロジェクトは変更しないでください。",
} satisfies Partial<Record<MessageKey, MessageEntry>>;
