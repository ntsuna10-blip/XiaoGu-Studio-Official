# Modified by XiaoGu Studio. URL matching from yt-dlp 2026.11.23 (Unlicense).
import struct

from ..compat import compat_ord
from .common import InfoExtractor
from ..utils import ExtractorError


class VideaIE(InfoExtractor):
    IE_NAME = 'Videa'
    _VALID_URL = '(?x)\n                    https?://\n                        videa(?:kid)?\\.hu/\n                        (?:\n                            videok/(?:[^/]+/)*[^?#&]+-|\n                            (?:videojs_)?player\\?.*?\\bv=|\n                            player/v/\n                        )\n                        (?P<id>[^?#&]+)\n                    '
    _EMBED_REGEX = ['<iframe[^>]+src=(["\\\'])(?P<url>(?:https?:)?//videa\\.hu/player\\?.*?\\bv=.+?)\\1']
    _WORKING = False

    def _real_extract(self, url):
        raise ExtractorError('Videa is not supported in this build', expected=True)

    @staticmethod
    def rc4(cipher_text, key):
        res = b''
        key_len = len(key)
        S = list(range(256))
        j = 0
        for i in range(256):
            j = (j + S[i] + ord(key[i % key_len])) % 256
            S[i], S[j] = (S[j], S[i])
        i = 0
        j = 0
        for m in range(len(cipher_text)):
            i = (i + 1) % 256
            j = (j + S[i]) % 256
            S[i], S[j] = (S[j], S[i])
            k = S[(S[i] + S[j]) % 256]
            res += struct.pack('B', k ^ compat_ord(cipher_text[m]))
        return res.decode()
