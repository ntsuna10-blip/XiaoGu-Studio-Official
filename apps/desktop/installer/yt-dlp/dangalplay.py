# Modified by XiaoGu Studio. URL matching from yt-dlp 2026.11.23 (Unlicense).
from .common import InfoExtractor
from ..utils import ExtractorError


class DangalPlayBaseIE(InfoExtractor):
    IE_NAME = 'DangalPlayBase'
    _WORKING = False

    def _real_extract(self, url):
        raise ExtractorError('Dangal Play is not supported in this build', expected=True)


class DangalPlayIE(DangalPlayBaseIE):
    IE_NAME = 'dangalplay'
    _VALID_URL = 'https?://(?:www\\.)?dangalplay.com/shows/(?P<series>[^/?#]+)/(?P<id>(?!episodes)[^/?#]+)/?(?:$|[?#])'


class DangalPlaySeasonIE(DangalPlayBaseIE):
    IE_NAME = 'dangalplay:season'
    _VALID_URL = 'https?://(?:www\\.)?dangalplay.com/shows/(?P<id>[^/?#]+)(?:/(?P<sub>ep-[^/?#]+)/episodes)?/?(?:$|[?#])'
