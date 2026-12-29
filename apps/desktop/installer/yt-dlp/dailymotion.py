# Modified by XiaoGu Studio. URL matching from yt-dlp 2026.11.23 (Unlicense).
import re

from ..utils import extract_attributes, unescapeHTML, update_url, url_or_none
from .common import InfoExtractor
from ..utils import ExtractorError


class DailymotionBaseInfoExtractor(InfoExtractor):
    IE_NAME = 'DailymotionBaseInfoExtract'
    _WORKING = False

    def _real_extract(self, url):
        raise ExtractorError('Dailymotion is not supported in this build', expected=True)


class DailymotionIE(DailymotionBaseInfoExtractor):
    IE_NAME = 'dailymotion'
    _VALID_URL = '(?ix)\n                    (?:https?:)?//\n                    (?:\n                        dai\\.ly/|\n                        (?:\n                            (?:(?:www|touch|geo)\\.)?dailymotion\\.[a-z]{2,3}|\n                            (?:www\\.)?lequipe\\.fr\n                        )/\n                        (?:\n                            swf/(?!video)|\n                            (?:(?:crawler|embed|swf)/)?video/|\n                            player(?:/[\\da-z]+)?\\.html\\?(?:video|(?P<is_playlist>playlist))=\n                        )\n                    )\n                    (?P<id>[^/?_&#]+)(?:[\\w-]*\\?playlist=(?P<playlist_id>x[0-9a-z]+))?\n    '
    _EMBED_REGEX = [f"""(?ix)<(?:(?:embed|iframe)[^>]+?src=|input[^>]+id=[\\'"]dmcloudUrlEmissionSelect[\\'"][^>]+value=)["\\'](?P<url>{_VALID_URL[5:]})"""]

    @classmethod
    def _extract_embed_urls(cls, url, webpage):
        yield from super()._extract_embed_urls(url, webpage)
        for mobj in re.finditer('(?s)DM\\.player\\([^,]+,\\s*{.*?video[\\\'"]?\\s*:\\s*["\\\']?(?P<id>[0-9a-zA-Z]+).+?}\\s*\\);', webpage):
            yield ('https://www.dailymotion.com/embed/video/' + mobj.group('id'))
        for mobj in re.finditer('(?s)<script [^>]*\\bsrc=(["\\\'])(?:https?:)?//[\\w-]+\\.dailymotion\\.com/player/(?:(?!\\1).)+\\1[^>]*>', webpage):
            attrs = extract_attributes(mobj.group(0))
            player_url = url_or_none(attrs.get('src'))
            if not player_url:
                continue
            player_url = player_url.replace('.js', '.html')
            if player_url.startswith('//'):
                player_url = f'https:{player_url}'
            if (video_id := attrs.get('data-video')):
                query_string = f'video={video_id}'
            elif (playlist_id := attrs.get('data-playlist')):
                query_string = f'playlist={playlist_id}'
            else:
                continue
            yield update_url(player_url, query=query_string)


class DailymotionPlaylistBaseIE(DailymotionBaseInfoExtractor):
    IE_NAME = 'DailymotionPlaylistBase'


class DailymotionPlaylistIE(DailymotionPlaylistBaseIE):
    IE_NAME = 'dailymotion:playlist'
    _VALID_URL = '(?:https?://)?(?:www\\.)?dailymotion\\.[a-z]{2,3}/playlist/(?P<id>x[0-9a-z]+)'

    @classmethod
    def _extract_embed_urls(cls, url, webpage):
        for mobj in re.finditer('<iframe[^>]+?src=(["\\\'])(?P<url>(?:https?:)?//(?:www\\.)?dailymotion\\.[a-z]{2,3}/widget/jukebox\\?.+?)\\1', webpage):
            for p in re.findall('list\\[\\]=/playlist/([^/]+)/', unescapeHTML(mobj.group('url'))):
                yield f'//dailymotion.com/playlist/{p}'


class DailymotionSearchIE(DailymotionPlaylistBaseIE):
    IE_NAME = 'dailymotion:search'
    _VALID_URL = 'https?://(?:www\\.)?dailymotion\\.[a-z]{2,3}/search/(?P<id>[^/?#]+)/videos'


class DailymotionUserIE(DailymotionPlaylistBaseIE):
    IE_NAME = 'dailymotion:user'
    _VALID_URL = 'https?://(?:www\\.)?dailymotion\\.[a-z]{2,3}/(?!(?:embed|swf|#|video|playlist|search|crawler)/)(?:(?:old/)?user/)?(?P<id>[^/?#]+)'
