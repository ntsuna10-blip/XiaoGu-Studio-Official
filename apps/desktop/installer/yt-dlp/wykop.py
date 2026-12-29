# Modified by XiaoGu Studio. URL matching from yt-dlp 2026.11.23 (Unlicense).
from .common import InfoExtractor
from ..utils import ExtractorError


class WykopBaseIE(InfoExtractor):
    IE_NAME = 'WykopBase'
    _WORKING = False

    def _real_extract(self, url):
        raise ExtractorError('Wykop is not supported in this build', expected=True)


class WykopDigIE(WykopBaseIE):
    IE_NAME = 'wykop:dig'
    _VALID_URL = 'https?://(?:www\\.)?wykop\\.pl/link/(?P<id>\\d+)'

    @classmethod
    def suitable(cls, url):
        return cls._match_valid_url(url) and (not WykopDigCommentIE.suitable(url))


class WykopDigCommentIE(WykopBaseIE):
    IE_NAME = 'wykop:dig:comment'
    _VALID_URL = 'https?://(?:www\\.)?wykop\\.pl/link/(?P<dig_id>\\d+)/[^/]+/komentarz/(?P<id>\\d+)'


class WykopPostIE(WykopBaseIE):
    IE_NAME = 'wykop:post'
    _VALID_URL = 'https?://(?:www\\.)?wykop\\.pl/wpis/(?P<id>\\d+)'

    @classmethod
    def suitable(cls, url):
        return cls._match_valid_url(url) and (not WykopPostCommentIE.suitable(url))


class WykopPostCommentIE(WykopBaseIE):
    IE_NAME = 'wykop:post:comment'
    _VALID_URL = 'https?://(?:www\\.)?wykop\\.pl/wpis/(?P<post_id>\\d+)/[^/#]+#(?P<id>\\d+)'
