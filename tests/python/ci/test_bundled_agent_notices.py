# SPDX-License-Identifier: GPL-3.0-or-later
"""A new OpenCode version must not ship with the notices and source pins of the old one."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_opencode_notices_and_source_pins_match_the_bundled_version():
    version = json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))['dependencies']['opencode-ai']
    notices = (ROOT / f'LICENSES/OpenCode-{version}-third-party-notices.txt').read_text(encoding='utf-8')
    script = (ROOT / 'scripts/release/opencode-sources.sh').read_text(encoding='utf-8')
    assert f'version={version}\n' in script
    commits = re.findall(r'^pack \w+ (\S+) ([0-9a-f]{40})', script, re.MULTILINE)
    assert len(commits) == 4
    for repository, commit in commits:
        assert re.search(rf'https://github\.com/{re.escape(repository)}\s+commit {commit}', notices)
    for text in ('GNU LIBRARY GENERAL PUBLIC LICENSE', 'GNU LESSER GENERAL PUBLIC LICENSE', 'Mozilla Public License',
                 'SIL OPEN FONT LICENSE', f'XiaoGu-Studio-opencode-{version}-sources.tar'):
        assert text in notices
