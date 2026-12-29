/** Japanese canvas text (Beta, not yet reviewed by a native speaker).
 * Added for XiaoGu Studio; based on OpenDirector (Apache-2.0). */
import type { MessageEntry, MessageKey } from "../../types.ts";

export const canvas = {
  "canvas.menu.downstreamUnavailable": "この接続先の種類には対応していないか、参照元の素材が利用できません",
  "canvas.linkImport.hint": "一般的な動画サイトの単一動画ページを指定してください（最大15分・512 MB）。再生リストやライブ配信には対応していません。利用権のある動画だけを読み込んでください。サイトによってはサーバーからのダウンロードが制限されるため、ファイルを保存してからアップロードしてください。",
  "canvas.linkImport.downloading": "動画をダウンロードして登録しています。長い動画は数分かかることがあります。",
  "canvas.linkImport.cancelledRegistered": "配置を中止しました：「{title}」は中止前に登録済みのため、素材ライブラリに入っていますがキャンバスには追加されていません。",
} satisfies Partial<Record<MessageKey, MessageEntry>>;
