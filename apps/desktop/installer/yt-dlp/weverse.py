# Modified by XiaoGu Studio. URL matching from yt-dlp 2026.11.23 (Unlicense).
from .common import InfoExtractor
from ..utils import ExtractorError


class WeverseBaseIE(InfoExtractor):
    IE_NAME = 'WeverseBase'
    _WORKING = False

    def _real_extract(self, url):
        raise ExtractorError('Weverse is not supported in this build', expected=True)


class WeverseIE(WeverseBaseIE):
    IE_NAME = 'Weverse'
    _VALID_URL = 'https?://(?:www\\.|m\\.)?weverse\\.io/(?P<artist>[^/?#]+)/live/(?P<id>[\\d-]+)'


class WeverseMediaIE(WeverseBaseIE):
    IE_NAME = 'WeverseMedia'
    _VALID_URL = 'https?://(?:www\\.|m\\.)?weverse\\.io/(?P<artist>[^/?#]+)/media/(?P<id>[\\d-]+)'


class WeverseMomentIE(WeverseBaseIE):
    IE_NAME = 'WeverseMoment'
    _VALID_URL = 'https?://(?:www\\.|m\\.)?weverse\\.io/(?P<artist>[^/?#]+)/moment/(?P<uid>[\\da-f]+)/post/(?P<id>[\\d-]+)'


class WeverseTabBaseIE(WeverseBaseIE):
    IE_NAME = 'WeverseTabBase'


class WeverseLiveTabIE(WeverseTabBaseIE):
    IE_NAME = 'WeverseLiveTab'
    _VALID_URL = 'https?://(?:www\\.|m\\.)?weverse\\.io/(?P<id>[^/?#]+)/live/?(?:[?#]|$)'


class WeverseMediaTabIE(WeverseTabBaseIE):
    IE_NAME = 'WeverseMediaTab'
    _VALID_URL = 'https?://(?:www\\.|m\\.)?weverse\\.io/(?P<id>[^/?#]+)/media(?:/|/all|/new)?(?:[?#]|$)'


class WeverseLiveIE(WeverseBaseIE):
    IE_NAME = 'WeverseLive'
    _VALID_URL = 'https?://(?:www\\.|m\\.)?weverse\\.io/(?P<id>[^/?#]+)/?(?:[?#]|$)'
