"""What this app is called and which version it is.

VERSION follows `version` in the root package.json; `node scripts/product-version.mjs --set` changes both.
UPSTREAM is the OpenDirector release this source was modified from. It is provenance, not a version of this app.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""
import re

VERSION = '1.0.0'
UPSTREAM = '0.1.10'


def python_version(version: str) -> str:
    """The same version as Python package metadata spells it: 1.0.0-rc.1 is 1.0.0rc1."""
    return re.sub(r'-(alpha|beta|rc)\.', lambda match: {'alpha': 'a', 'beta': 'b', 'rc': 'rc'}[match[1]], version)
