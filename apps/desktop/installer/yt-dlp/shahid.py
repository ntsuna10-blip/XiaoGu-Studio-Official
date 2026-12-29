# Modified by XiaoGu Studio: the upstream Shahid implementation is not included.
from .common import InfoExtractor
from ..utils import ExtractorError


class ShahidBaseIE(InfoExtractor):
    _WORKING = False

    def _real_extract(self, url):
        raise ExtractorError('Shahid is not supported in this build', expected=True)


class ShahidIE(ShahidBaseIE):
    _VALID_URL = r'https?://shahid\.mbc\.net/[a-z]{2}/(?:serie|show|movie)s/[^/]+/(?P<type>episode|clip|movie)-(?P<id>\d+)'


class ShahidShowIE(ShahidBaseIE):
    _VALID_URL = r'https?://shahid\.mbc\.net/[a-z]{2}/(?:show|serie)s/[^/]+/(?:show|series)-(?P<id>\d+)'
