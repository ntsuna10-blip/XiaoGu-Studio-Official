# Modified by XiaoGu Studio. URL matching from yt-dlp 2026.11.23 (Unlicense).
from .common import InfoExtractor
from ..utils import ExtractorError


class AbemaTVBaseIE(InfoExtractor):
    IE_NAME = 'AbemaTVBase'
    _WORKING = False

    def _real_extract(self, url):
        raise ExtractorError('ABEMA is not supported in this build', expected=True)


class AbemaTVIE(AbemaTVBaseIE):
    IE_NAME = 'AbemaTV'
    _VALID_URL = 'https?://abema\\.tv/(?P<type>now-on-air|video/episode|channels/.+?/slots)/(?P<id>[^?/]+)'


class AbemaTVTitleIE(AbemaTVBaseIE):
    IE_NAME = 'AbemaTVTitle'
    _VALID_URL = 'https?://abema\\.tv/video/title/(?P<id>[^?/#]+)/?(?:\\?(?:[^#]+&)?s=(?P<season>[^&#]+))?'
