"""Rebuild the Taiwan Traditional Chinese catalog from zh-CN.

XiaoGu Studio build step, not a runtime dependency. Needs OpenCC 1.4.2 (Apache-2.0):

    python -m pip install OpenCC==1.4.2
    python scripts/build_zh_tw.py            rewrite the catalog
    python scripts/build_zh_tw.py --check    fail when it is out of date
"""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / 'apps/web/src/i18n/messages/zh-TW/catalog.ts'
HEAD = '''// XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
// Generated from zh-CN by scripts/build_zh_tw.py. Edit that script or xiaogu.ts, not this file.
import type { MessageEntry } from "../../types.ts";

export const traditional: Record<string, MessageEntry> = '''
# OpenCC s2twp covers characters and common software terms. These are this app's own words, in Taiwan usage.
TERMS = [
    ('籤核', '簽核'),
    ('關鍵幀', '關鍵影格'), ('首尾幀', '首尾格'), ('首幀', '首格'), ('尾幀', '尾格'), ('逐幀', '逐格'), ('幀率', '影格率'),
    ('插幀', '補格'), ('抽幀', '抽格'), ('單幀', '單格'), ('幀', '影格'),
    ('流水線', '流程'), ('工程', '專案'), ('專案專案', '專案'), ('時間線', '時間軸'), ('配置', '設定'), ('本地', '本機'), ('對話方塊', '對話框'),
    ('視訊記憶體', '顯示卡記憶體'), ('質量', '品質'), ('文本', '文字'), ('拖動', '拖曳'), ('回車鍵', 'Enter 鍵'), ('回車', 'Enter'),
    ('渲染', '算圖'), ('只讀', '唯讀'), ('智慧體', '代理'), ('智能體', '代理'), ('賬號', '帳號'), ('賬戶', '帳戶'), ('登入態', '登入狀態'),
    ('臺', '台'), ('檔案夾', '資料夾'), ('設定檔案', '設定檔'), ('組裝', '組合'), ('畫素', '像素'), ('會話', '對話'), ('當前', '目前'),
    ('型別', '類型'), ('復用', '重用'), ('匹配', '相符'), ('獲取', '取得'), ('新增到', '加入'), ('缺失', '遺失'),
    ('區域性', '局部'), ('撤銷', '復原'), ('新建', '新增'), ('服務端', '伺服器'),
]
# "應用" is an app in some sentences and "apply" in the rest.
APP = re.compile('(?<=這個)應用|(?<=本)應用(?=資源)|(?<=桌面)應用|(?<=所有)應用|(?<=其他)應用|(?<=啟動)應用|(?<=，但)應用(?=找不到)'
                 '|(?<=選擇)應用(?=的)|(?<=「)應用(?= →)|應用(?=設定|限制)')


def read_simplified() -> dict:
    script = "import { zhCN } from './apps/web/src/i18n/messages/zh-CN/index.ts'; process.stdout.write(JSON.stringify(zhCN));"
    return json.loads(subprocess.run(['node', '--input-type=module', '-e', script], cwd=ROOT, check=True,
                                     capture_output=True, encoding='utf-8').stdout)


def build() -> str:
    import opencc
    converter = opencc.OpenCC('s2twp')

    def convert(value):
        if isinstance(value, dict):
            return {key: convert(item) for key, item in value.items()}
        # Placeholders and quoted code stay exactly as they are.
        parts = re.split(r'(\{\w+\}|`[^`]*`)', value)
        for index in range(0, len(parts), 2):
            text = converter.convert(parts[index])
            for source, target in TERMS:
                text = text.replace(source, target)
            text = re.sub('應用(?!程式)', '套用', APP.sub('應用程式', text))
            parts[index] = text.replace('“', '「').replace('”', '」')
        return ''.join(parts)

    return HEAD + json.dumps({key: convert(value) for key, value in read_simplified().items()}, ensure_ascii=False, indent=2) + ';\n'


if __name__ == '__main__':
    result = build()
    if '--check' in sys.argv:
        if TARGET.read_text(encoding='utf-8') != result:
            raise SystemExit('zh-TW catalog is out of date: run scripts/build_zh_tw.py')
        print('zh-TW catalog verified')
    else:
        TARGET.write_text(result, encoding='utf-8')
        print(f'Wrote {TARGET.relative_to(ROOT)}')
