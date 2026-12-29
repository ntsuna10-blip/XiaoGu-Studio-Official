# Modified by XiaoGu Studio. URL matching from yt-dlp 2026.11.23 (Unlicense).
from .common import InfoExtractor
from ..utils import ExtractorError


class LocoIE(InfoExtractor):
    IE_NAME = 'Loco'
    _VALID_URL = 'https?://(?:www\\.)?loco\\.com/(?P<type>streamers|stream)/(?P<id>[^/?#]+)'
    _WORKING = False

    def _real_extract(self, url):
        raise ExtractorError('Loco is not supported in this build', expected=True)
